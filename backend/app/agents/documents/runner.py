"""
④書類作成 → ⑤事実確認 → ⑤'採用担当役 の掛け合い（最大3往復）

1往復 = 書く（1回）→ 裏を取る（機械の確認＋LLM 1回）→ 突き返す（1回）。
事実確認で外す文が無く、採用担当役が満足したら、その時点で終わる。
最後の往復でも残った「要修正・削除」の文は、仕上がりから外す（DB に無いことを書類に残さない）。

企業の公式サイトの URL（または貼り付けた本文）があれば、最初に②解析担当が「求める人物像」を整理する（LLM 1回。
同じ URL は7日間使い回す）。読めなかったときは、企業研究なしで書く。

画面（SSE）に送るイベント:
  {"type": "status", "agent": "parser", "round": 0, "message": "..."}   … 企業研究の進み具合
  {"type": "company", "company": {...}}                       … 整理した企業の情報（schemas.CompanyInfo の形）
  {"type": "notice", "message": "..."}                        … 企業のページを読めなかった など（続けて書く）
  {"type": "status", "agent": "writer"|"fact_checker"|"recruiter", "round": 1, "message": "..."}
  {"type": "draft", "round": 1, "sections": [...]}          … 原稿（文ごとに ID と根拠）
  {"type": "check", "round": 1, "checks": [...], "rejected": 2}  … 事実確認の結果
  {"type": "review", "round": 1, "satisfied": false, "verdictLine": "...", "comments": [...]}
  {"type": "document", "document": {...}}                    … 仕上がり（schemas.DocumentItem の形）
  {"type": "error", "message": "..."}
  {"type": "done"}
"""
from __future__ import annotations

from typing import AsyncIterator, Literal, Optional, Protocol

from pydantic import BaseModel, Field

from app.agents.documents import prompts
from app.agents.llm import build_model, env_int, model_name, provider
from app.db.session import SessionLocal
from app.db.models import CompanyProfile
from app.schemas import CompanyInfo, DocumentItem
from app.services import company, documents, factdb, jobs


# ---- LLM に返してもらう形 ----
class DraftSentence(BaseModel):
    text: str = Field(description="1文")
    facts: list[str] = Field(default_factory=list, description="根拠の参照ID（例：task:12, ach:3）。aspiration 以外は1つ以上")
    aspiration: bool = Field(False, description="意欲・志望の文（経験を述べない）なら true")


class DraftSection(BaseModel):
    heading: str = Field(description="見出し")
    project: Optional[str] = Field(None, description="プロジェクトの見出しならプロジェクトID（例：P001）")
    sentences: list[DraftSentence]


class Draft(BaseModel):
    """書類の原稿"""

    sections: list[DraftSection]


class SentenceCheck(BaseModel):
    id: str = Field(description="文ID（例：2-3）")
    expression_level: Literal["事実", "解釈", "誇張"]
    verdict: Literal["OK", "要修正", "削除"]
    note: str = Field("", description="要修正・削除の理由（40文字程度）")


class CheckResult(BaseModel):
    """事実確認の結果（すべての文について）"""

    checks: list[SentenceCheck]


class ReviewComment(BaseModel):
    target: str = Field(description="文ID か「全体」")
    comment: str = Field(description="弱い・刺さらない点と、どう直すか（事実の範囲で）")
    facts: list[str] = Field(default_factory=list, description="使うとよい未使用の事実の参照ID")


class Review(BaseModel):
    """採用担当役の講評"""

    satisfied: bool = Field(description="書類選考を通す水準なら true")
    verdict_line: str = Field(description="人事としての一言（30文字以内）")
    comments: list[ReviewComment] = Field(default_factory=list, description="多くても5つ")


class CompanyAnalysis(BaseModel):
    """企業研究（公式サイトの本文の整理）"""

    company: str = Field("", description="会社名")
    business: str = Field("", description="事業の内容（60文字程度）")
    ideal_candidate: list[str] = Field(default_factory=list, description="求める人物像（多くても6つ）")
    values: list[str] = Field(default_factory=list, description="価値観・行動指針（多くても6つ）")
    keywords: list[str] = Field(default_factory=list, description="書類で使うと響きそうな言葉（多くても8つ）")


# ---- 3役＋企業研究（本物の LLM とデモの台本で、同じ形にする） ----
class Agents(Protocol):
    async def analyze(self, message: str, ctx: dict) -> CompanyAnalysis: ...
    async def write(self, message: str, ctx: dict) -> Draft: ...
    async def check(self, message: str, ctx: dict) -> CheckResult: ...
    async def review(self, message: str, ctx: dict) -> Review: ...


async def _structured(output_model, system: str, message: str, max_tokens: int):
    """LLM を1回呼んで、output_model の形で受け取る"""
    model = build_model(max_tokens)
    result = None
    messages = [{"role": "user", "content": [{"text": message}]}]
    async for ev in model.structured_output(output_model, messages, system_prompt=system):
        if "output" in ev:
            result = ev["output"]
    if result is None:
        raise RuntimeError("LLM から結果を受け取れませんでした")
    return result


class LlmAgents:
    async def analyze(self, message: str, ctx: dict) -> CompanyAnalysis:
        return await _structured(CompanyAnalysis, prompts.ANALYZER_SYSTEM, message, env_int("ANALYZER_MAX_TOKENS", 1500))

    async def write(self, message: str, ctx: dict) -> Draft:
        return await _structured(Draft, prompts.WRITER_SYSTEM, message, env_int("DOCUMENT_MAX_TOKENS", 8000))

    async def check(self, message: str, ctx: dict) -> CheckResult:
        return await _structured(CheckResult, prompts.CHECKER_SYSTEM, message, env_int("CHECKER_MAX_TOKENS", 4000))

    async def review(self, message: str, ctx: dict) -> Review:
        return await _structured(Review, prompts.REVIEWER_SYSTEM, message, env_int("REVIEWER_MAX_TOKENS", 2000))


def default_agents() -> Agents:
    if provider() == "demo":
        from app.agents.documents.demo import DemoAgents

        return DemoAgents()
    return LlmAgents()


# ---- 掛け合い ----
def _numbered(draft: Draft, facts: list[dict]) -> tuple[list[dict], dict[str, dict]]:
    """原稿に文IDと、機械の確認結果（根拠・問題）を付ける。画面とプロンプトの両方で使う形"""
    sections = [s.model_dump() for s in draft.sections]
    auto = documents.check_refs(facts, sections)
    out = []
    for si, sec in enumerate(sections, start=1):
        sents = []
        for ti, s in enumerate(sec["sentences"], start=1):
            sid = f"{si}-{ti}"
            sents.append({"id": sid, "text": s["text"], "facts": s["facts"], "aspiration": s["aspiration"],
                          "refs": auto[sid]["refs"], "problem": auto[sid]["problem"]})
        out.append({"heading": sec["heading"], "project": sec["project"], "sentences": sents})
    return out, auto


def _merge_checks(numbered: list[dict], result: CheckResult) -> dict[str, dict]:
    """LLM の判定に、機械の確認を上書きする（機械が見つけた問題は必ず削除）。判定漏れの文は要修正にする。
    「主導」「貴社の研修で学び」などの使わない書き方が残っていれば要修正にする"""
    by_id = {c.id: c for c in result.checks}
    out = {}
    for sec in numbered:
        for s in sec["sentences"]:
            c = by_id.get(s["id"])
            v = {"verdict": c.verdict, "expression_level": c.expression_level, "note": c.note} if c else \
                {"verdict": "要修正", "expression_level": None, "note": "事実確認の判定がありません"}
            if s["problem"]:
                v = {"verdict": "削除", "expression_level": v["expression_level"] or "誇張", "note": s["problem"]}
            elif v["verdict"] == "OK" and (note := documents.avoid_note(s["text"])):
                # 根拠があっても、使わない方針の書き方は書き直させる（LLM の見落としを機械で拾う）
                v = {**v, "verdict": "要修正", "note": note}
            out[s["id"]] = v
    return out


def _feedback(numbered: list[dict], verdicts: dict[str, dict], review: Review) -> str:
    text = {s["id"]: s["text"] for sec in numbered for s in sec["sentences"]}
    lines = ["## 事実確認担当（直すこと）"]
    lines += [f"- {sid}「{text[sid]}」→ {v['verdict']}：{v['note']}" for sid, v in verdicts.items() if v["verdict"] != "OK"]
    if len(lines) == 1:
        lines.append("- 指摘なし")
    lines.append("## 採用担当役（事実の範囲で反映すること）")
    lines += [f"- {c.target}：{c.comment}" + (f"（使える事実：{', '.join(c.facts)}）" if c.facts else "")
              for c in review.comments] or ["- 指摘なし"]
    return "\n".join(lines)


def _plain(numbered: list[dict]) -> list[dict]:
    """書き直し用に渡す前回の原稿（画面用の情報を除く）"""
    return [{"heading": sec["heading"], "project": sec["project"],
             "sentences": [{"id": s["id"], "text": s["text"], "facts": s["facts"], "aspiration": s["aspiration"]}
                           for s in sec["sentences"]]} for sec in numbered]


async def _research(doc_id: str, agents: Agents, ctx: dict) -> AsyncIterator[dict]:
    """企業研究：公式サイトを1ページ読み（または貼り付けた本文を使い）、求める人物像を整理して書類に紐づける。
    結果は ctx["company"] に入れる。読めなければ notice を流して、企業研究なしで続ける"""
    with SessionLocal() as db:
        doc = documents.get_document(db, doc_id)
        url, profile_id = doc.company_url, doc.company_profile_id
    if not url and not profile_id:
        return
    yield {"type": "status", "agent": "parser", "round": 0,
           "message": "企業の公式サイトを読んでいます" if url and not profile_id else "企業の情報を読んでいます"}
    try:
        with SessionLocal() as db:
            row = db.get(CompanyProfile, profile_id) if profile_id else company.cached(db, url)
            row_id = row.id if row else None
        if row_id is None:
            _, title, text = await company.fetch_page(url)  # 1ページだけ。リンクはたどらない
            with SessionLocal() as db:
                row_id = company.save_page(db, url=url, title=title, text=text).id
        with SessionLocal() as db:
            row = db.get(CompanyProfile, row_id)
            if not row.profile:
                yield {"type": "status", "agent": "parser", "round": 0, "message": "求める人物像を整理しています"}
                analysis = await agents.analyze(
                    prompts.build_analyzer_message(url=row.url, title=row.page_title, text=row.text),
                    {**ctx, "page_text": row.text, "page_title": row.page_title})
                company.save_analysis(db, row, analysis.model_dump(), model_name())
            doc = documents.get_document(db, doc_id)
            doc.company_profile_id = row.id
            db.commit()
            ctx["company"] = {"ref": f"company:{row.id}", "profile": row.profile, "row_id": row.id}
            info = CompanyInfo.model_validate(company.profile_to_dict(row))
        yield {"type": "company", "company": info.model_dump(mode="json", by_alias=True)}
    except company.CompanyError as e:
        yield {"type": "notice", "message": f"{e}（今回は企業研究なしで書きます）"}


async def write_document(doc_id: str, agents: Optional[Agents] = None,
                         max_rounds: Optional[int] = None) -> AsyncIterator[dict]:
    """書類を作って保存し、掛け合いの様子をイベントで流す"""
    agents = agents or default_agents()
    max_rounds = max(1, min(max_rounds or env_int("DOCUMENT_MAX_ROUNDS", 3), 3))
    try:
        with SessionLocal() as db:
            doc = documents.get_document(db, doc_id)
            kind, role = doc.kind, doc.target_role
            job = None
            if doc.job_id:
                j = jobs.get_job(db, doc.job_id)
                job = {"id": j.id, "title": j.title, "company": j.company, "summary": j.summary,
                       "required_skills": j.required_skills, "preferred_skills": j.preferred_skills,
                       "raw_text": j.raw_text}
            projects = [factdb.project_to_dict(p) for p in factdb.list_projects(db)]
        # 3役に渡す材料（デモの台本は、プロンプトの文字列ではなくこちらを見て動く）
        ctx = {"kind": kind, "role": role, "job": job, "projects": projects, "company": None}

        async for ev in _research(doc_id, agents, ctx):
            yield ev
        with SessionLocal() as db:
            j = jobs.get_job(db, job["id"]) if job else None
            row = db.get(CompanyProfile, ctx["company"]["row_id"]) if ctx["company"] else None
            facts = documents.document_facts(db, j, row)
        ctx["facts"] = facts
        company_ctx = ctx["company"]

        previous, feedback = None, None
        numbered, verdicts = [], {}
        for rnd in range(1, max_rounds + 1):
            msg = "原稿を書いています" if rnd == 1 else f"指摘を反映して書き直しています（{rnd}回目）"
            yield {"type": "status", "agent": "writer", "round": rnd, "message": msg}
            draft = await agents.write(prompts.build_writer_message(
                kind=kind, facts=facts, job=job, role=role, previous=previous, feedback=feedback,
                company=company_ctx), ctx)
            numbered, _ = _numbered(draft, facts)
            yield {"type": "draft", "round": rnd, "sections": numbered}

            yield {"type": "status", "agent": "fact_checker", "round": rnd, "message": "1文ずつ、根拠と照らし合わせています"}
            sentences = [s for sec in numbered for s in sec["sentences"]]
            ctx["sentences"], ctx["sections"] = sentences, numbered
            result = await agents.check(prompts.build_checker_message(sentences=sentences, facts=facts), ctx)
            verdicts = _merge_checks(numbered, result)
            rejected = sum(1 for v in verdicts.values() if v["verdict"] != "OK")
            yield {"type": "check", "round": rnd, "rejected": rejected,
                   "checks": [{"id": k, "expressionLevel": v["expression_level"], "verdict": v["verdict"],
                               "note": v["note"]} for k, v in verdicts.items()]}

            yield {"type": "status", "agent": "recruiter", "round": rnd, "message": "採用担当の目線で読んでいます"}
            review = await agents.review(prompts.build_reviewer_message(
                kind=kind, sections=numbered, facts=facts, job=job, role=role, company=company_ctx), ctx)
            yield {"type": "review", "round": rnd, "satisfied": review.satisfied,
                   "verdictLine": review.verdict_line, "comments": [c.model_dump() for c in review.comments]}

            with SessionLocal() as db:
                documents.add_round(db, documents.get_document(db, doc_id), {
                    "round": rnd, "draft": _plain(numbered), "checks": verdicts,
                    "review": review.model_dump(),
                })
            if rejected == 0 and review.satisfied:
                break
            previous, feedback = _plain(numbered), _feedback(numbered, verdicts, review)

        sections = [{"heading": sec["heading"], "project": sec["project"],
                     "sentences": [{"text": s["text"], "facts": s["facts"], "aspiration": s["aspiration"]}
                                   for s in sec["sentences"]]} for sec in numbered]
        with SessionLocal() as db:
            doc = documents.finalize(db, documents.get_document(db, doc_id), sections, verdicts, facts, model_name())
            item = DocumentItem.model_validate(documents.document_to_dict(doc))
            yield {"type": "document", "document": item.model_dump(mode="json", by_alias=True)}
    except Exception as e:  # 画面にエラーを表示できるように。書類は「失敗」にしておく
        message = f"{type(e).__name__}: {e}"
        try:
            with SessionLocal() as db:
                documents.fail(db, documents.get_document(db, doc_id), message)
        except Exception:
            pass
        yield {"type": "error", "message": message}
    yield {"type": "done"}
