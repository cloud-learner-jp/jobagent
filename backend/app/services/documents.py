"""
応募書類（フェーズ3）の読み書きと、文ごとの根拠の確認

- 書類に使ってよい事実は document_facts() だけ（確定・想起の事実と自己学習。推定は入れない）
- check_refs() は LLM を使わない機械的な確認：根拠の無い文・一覧に無い参照ID・推定の事実を使った文を見つける
- 仕上げ（finalize）で、確認に通らなかった文を外し、残った文を claims に1文1行で残す
"""
from __future__ import annotations

import re
from datetime import timezone
from typing import Optional

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, object_session

from app.db.models import DOC_KIND, Claim, CompanyProfile, Document, Episode, Job
from app.services import company, factdb

DOC_TITLES = {
    "pr_motivation": "自己PR・志望動機",
    "resume_apply": "職務経歴書（応募用）",
    "resume_interview": "職務経歴書（面談用）",
}
# 求人が必須の書類（志望動機は求人が無いと書けない）
NEEDS_JOB = ("pr_motivation",)

# 根拠にできる事実の種類（usable=確定・想起の実務 / learning=自己学習 / job=求人の本文 / company=企業の公式サイト）
ALLOWED_KINDS = (factdb.FACT_KIND_USABLE, factdb.FACT_KIND_LEARNING, "job", "company")
MAX_COMPANY_TEXT = 30_000  # 貼り付けた企業の情報の上限（文字）


# 書類に使わない強い言葉（オーナーの方針：根拠があっても柔らかく言い換える）。
# 「リードタイム」のような技術用語は対象外
SOFTEN_WORDS = re.compile(r"主導|牽引|指揮|リード(?!タイム)")
SOFTEN_NOTE = "「主導」などの強い言葉は使わない方針です。「自ら提案し」「中心となって進め」「取りまとめ」などに言い換えてください"


# 中途採用の書類なので、「入社後に研修で学ぶ・教えてもらう」という受け身の書き方はしない（オーナーの方針）
TRAINEE_WORDS = re.compile(r"(貴社|御社|入社後)の?研修|研修(で|を通じ|を通し|を受け)|教えていただ|学ばせていただ|ご指導")
TRAINEE_NOTE = ("中途採用なので、研修で学ぶ・教えてもらう書き方はしません。「これまでの経験と、自己研鑽で学んでいる〜を活かし」"
                "「キャッチアップしながら」など、自分から貢献する書き方にしてください")


def strong_word(text: str) -> Optional[str]:
    """書類に使わない強い言葉が含まれていれば、その言葉を返す"""
    m = SOFTEN_WORDS.search(text)
    return m.group(0) if m else None


def avoid_note(text: str) -> Optional[str]:
    """書類で使わない方針の書き方が含まれていれば、直し方（note）を返す。無ければ None"""
    if strong_word(text):
        return SOFTEN_NOTE
    if TRAINEE_WORDS.search(text):
        return TRAINEE_NOTE
    return None


class DocumentError(ValueError):
    """入力値の誤り（画面にそのまま表示する）"""


# ------------------------------------------------------------
# 書類に使う事実
# ------------------------------------------------------------
def _episode_text(e: Episode) -> str:
    parts = [("状況", e.situation), ("課題", e.task), ("行動", e.action), ("結果", e.result), ("学び", e.learned)]
    body = " / ".join(f"{k}:{v}" for k, v in parts if v)
    return f"{e.project_id} のエピソード：{e.title}" + (f"（{body}）" if body else "")


def document_facts(db: Session, job: Optional[Job] = None, company_row: Optional[CompanyProfile] = None) -> list[dict]:
    """書類の根拠にできる事実の一覧（matching_facts と同じ形）。

    - 推定（vague）の事実は入れない（書類には使わないので、書く側に見せない）
    - 面談で話せるよう、エピソード（ep:）も入れる
    - 求人があれば、その本文を job:<ID> として入れる（志望動機の「貴社の〜」の根拠）
    - 企業研究があれば company:<ID> として入れる（企業の事業・価値観に触れる文の根拠。経験の根拠にはならない）
    """
    facts = [f for f in factdb.matching_facts(db) if f["kind"] != factdb.FACT_KIND_VAGUE]
    for e in db.scalars(select(Episode).order_by(Episode.id)):
        if e.confidence in factdb.USABLE:
            facts.append({
                "ref": f"ep:{e.id}", "kind": factdb.FACT_KIND_USABLE, "project": e.project_id,
                "label": f"{e.project_id} エピソード：{e.title}", "text": _episode_text(e),
            })
    if job is not None:
        facts.append({
            "ref": f"job:{job.id}", "kind": "job", "project": None,
            "label": f"求人 {job.id}：{job.title or ''} {job.company or ''}".strip(),
            "text": f"応募先の求人 {job.id}（本文は別に渡す）",
        })
    if company_row is not None and company_row.profile:
        name = (company_row.profile or {}).get("company") or company_row.page_title or "応募先企業"
        facts.append({
            "ref": f"company:{company_row.id}", "kind": "company", "project": None,
            "label": f"企業研究：{name}", "text": company.profile_fact_text(company_row),
        })
    return facts


def target_role(db: Session, override: Optional[str] = None) -> Optional[str]:
    """詳しく書く職種。指定が無ければ希望条件の「希望職種」（書類に使う希望条件はこれだけ）"""
    if override and override.strip():
        return override.strip()
    roles = factdb.get_preferences(db)["desired_roles"]
    return "・".join(roles) if roles else None


# ------------------------------------------------------------
# 機械的な根拠の確認（LLM を使わない）
# ------------------------------------------------------------
def sentence_ids(sections: list[dict]) -> list[tuple[str, dict]]:
    """文に「見出し番号-文番号」の ID を振る（どちらも1から。例：2-3 は2つ目の見出しの3文目）"""
    out = []
    for si, sec in enumerate(sections, start=1):
        for ti, s in enumerate(sec.get("sentences") or [], start=1):
            out.append((f"{si}-{ti}", s))
    return out


def check_refs(facts: list[dict], sections: list[dict]) -> dict[str, dict]:
    """文ごとに、根拠の参照IDを確かめる。{文ID: {"refs": [...], "problem": str|None}}

    - aspiration（意欲・志望。経験を述べない文）は根拠なしでよい
    - それ以外は、使ってよい事実の参照IDが1つ以上必要
    - 一覧に無いID（作った ID・推定の事実）は捨てる。全部捨てたら「根拠なし」
    """
    out: dict[str, dict] = {}
    for sid, s in sentence_ids(sections):
        raw = [str(r).strip() for r in (s.get("facts") or [])]
        refs = factdb.resolve_fact_refs(facts, raw, ALLOWED_KINDS)
        problem = None
        if not s.get("aspiration"):
            unknown = [r for r in raw if r not in {x["ref"] for x in refs}]
            if not refs:
                problem = "根拠の事実がありません（経歴DBに無いことは書けません）"
            elif unknown:
                problem = f"使えない参照IDがあります：{', '.join(unknown)}（推定の事実・一覧に無い ID）"
        out[sid] = {"refs": refs, "problem": problem}
    return out


# ------------------------------------------------------------
# 書類の作成・保存
# ------------------------------------------------------------
def _next_id(db: Session) -> str:
    ids = db.scalars(select(Document.id)).all()
    nums = [int(i[1:]) for i in ids if i.startswith("D") and i[1:].isdigit()]
    return f"D{(max(nums) + 1) if nums else 1:03d}"


def create_document(db: Session, *, kind: str, job_id: Optional[str] = None,
                    role: Optional[str] = None, company_url: Optional[str] = None,
                    company_text: Optional[str] = None) -> Document:
    """書類の行を作る（中身は runner が掛け合いで書く）。

    企業の情報は、公式サイトの URL（runner が1ページだけ読む）か、貼り付けた本文のどちらか。
    URL はここで「読んでよい URL か」だけ確かめる（求人サイト・社内のアドレスは不可）
    """
    if kind not in DOC_KIND:
        raise DocumentError(f"書類の種類が不正です：{kind}")
    if kind in NEEDS_JOB and not job_id:
        raise DocumentError("自己PR・志望動機は、求人を選んでから作成してください")
    if job_id and db.get(Job, job_id) is None:
        raise DocumentError(f"求人 {job_id} は存在しません")
    if not factdb.list_projects(db):
        raise DocumentError("経歴DBが空です。先にインタビューで経歴を登録してください")
    url, profile_id = None, None
    if company_text and company_text.strip():
        if len(company_text) > MAX_COMPANY_TEXT:
            raise DocumentError(f"貼り付けた企業の情報が長すぎます（{MAX_COMPANY_TEXT}文字まで）")
        profile_id = company.save_page(db, url=None, title=None, text=company_text.strip()).id
    elif company_url and company_url.strip():
        try:
            url = company.validate_url(company_url)
        except company.CompanyError as e:
            raise DocumentError(str(e)) from e
    doc = Document(
        id=_next_id(db), kind=kind, job_id=job_id or None, target_role=target_role(db, role),
        status="drafting", title=DOC_TITLES[kind], rounds=[],
        company_url=url, company_profile_id=profile_id,
    )
    db.add(doc)
    db.commit()
    return doc


def get_document(db: Session, doc_id: str) -> Document:
    doc = db.get(Document, doc_id)
    if doc is None:
        raise DocumentError(f"書類 {doc_id} は存在しません")
    return doc


def list_documents(db: Session) -> list[Document]:
    return list(db.scalars(select(Document).order_by(Document.created_at.desc(), Document.id.desc())))


def add_round(db: Session, doc: Document, record: dict) -> None:
    # JSON の列は「中身を書き換えた」だけでは保存されないので、新しいリストを入れ直す
    doc.rounds = [*(doc.rounds or []), record]
    db.commit()


def finalize(db: Session, doc: Document, sections: list[dict], verdicts: dict[str, dict],
             facts: list[dict], model: str) -> Document:
    """最終版を保存する。確認に通らなかった文（OK 以外）は外し、残った文を claims に残す

    verdicts: {文ID: {"verdict": "OK"|"要修正"|"削除", "expression_level": ..., "note": ...}}
    """
    refs = check_refs(facts, sections)
    final, dropped = [], 0
    db.execute(delete(Claim).where(Claim.document_id == doc.id))  # 作り直したときは前の根拠を消す
    for si, sec in enumerate(sections, start=1):
        kept = []
        for ti, s in enumerate(sec.get("sentences") or [], start=1):
            sid = f"{si}-{ti}"
            v = verdicts.get(sid) or {}
            if refs[sid]["problem"] or v.get("verdict", "OK") != "OK":
                dropped += 1
                continue
            item = {"text": s["text"], "facts": refs[sid]["refs"], "aspiration": bool(s.get("aspiration")),
                    "level": v.get("expression_level")}
            kept.append(item)
            db.add(Claim(
                document_id=doc.id, sentence=s["text"],
                fact_refs=[r["ref"] for r in refs[sid]["refs"]],
                expression_level=v.get("expression_level"), verdict="OK", reviewer_note=v.get("note") or None,
            ))
        if kept:
            final.append({"heading": sec.get("heading") or "", "project": sec.get("project"), "sentences": kept})
    doc.sections = final
    doc.dropped_sentences = dropped
    doc.status = "done"
    doc.model = model
    doc.error = None
    db.commit()
    return doc


def fail(db: Session, doc: Document, message: str) -> None:
    doc.status = "failed"
    doc.error = message
    db.commit()


def _utc_iso(dt) -> Optional[str]:
    """SQLite の時刻はタイムゾーン無しの UTC で返ってくる。画面が日本時間に直せるよう、UTC と明記する"""
    if dt is None:
        return None
    return (dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).isoformat()


def document_to_dict(doc: Document) -> dict:
    """画面用（schemas.DocumentItem の形）"""
    db = object_session(doc)
    row = db.get(CompanyProfile, doc.company_profile_id) if db is not None and doc.company_profile_id else None
    return {
        "company_url": doc.company_url,
        "company": company.profile_to_dict(row) if row is not None and row.profile else None,
        "id": doc.id,
        "kind": doc.kind,
        "title": doc.title or DOC_TITLES.get(doc.kind, doc.kind),
        "job_id": doc.job_id,
        "target_role": doc.target_role,
        "status": doc.status,
        "sections": doc.sections or [],
        "rounds": len(doc.rounds or []),
        "dropped_sentences": doc.dropped_sentences or 0,
        "error": doc.error,
        "model": doc.model,
        "created_at": _utc_iso(doc.created_at),
    }
