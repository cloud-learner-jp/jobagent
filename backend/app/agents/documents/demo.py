"""
デモモードの書類作成（APIキーなしで、掛け合いの流れを画面で確認するための台本）

- 1往復目：書く役が、わざと盛った文（根拠なしの「主導」）を混ぜ、成果の数字も使わない
  → 事実確認担当が「根拠が、ない。」で削除、採用担当役が「数字が無い」と突き返す
- 2往復目：盛った文を消し、成果を足して書き直す → 両方 OK で仕上がり
- 企業研究：本文から「求める」「価値観」などを含む行を拾うだけの簡易版。
  整理できたら、自己PR・志望動機の締めに、企業の価値観に触れる文（根拠 company:）を足す

文は経歴DBの事実から機械的に組み立てるので、根拠の確認・保存は本物と同じルールを通る。
"""
from __future__ import annotations

import asyncio
import os

from app.agents.documents.runner import (
    CheckResult, CompanyAnalysis, Draft, DraftSection, DraftSentence, Review, ReviewComment, SentenceCheck,
)
from app.agents.matcher.demo import _keywords

OVERCLAIM = "プロジェクト全体の改革を主導し、運用コストを大幅に削減しました。"


async def _wait() -> None:
    await asyncio.sleep(float(os.getenv("DOCUMENT_DEMO_DELAY") or 0.6))


def _s(text: str, *refs: str, aspiration: bool = False) -> DraftSentence:
    return DraftSentence(text=text, facts=list(refs), aspiration=aspiration)


def _by_project(facts: list[dict]) -> dict[str, dict[str, list[dict]]]:
    """{P001: {"task": [...], "tool": [...], "ach": [...], "ep": [...]}}"""
    out: dict[str, dict[str, list[dict]]] = {}
    for f in facts:
        if f.get("project") and f["kind"] == "usable":
            kind = f["ref"].split(":")[0]
            out.setdefault(f["project"], {}).setdefault(kind, []).append(f)
    return out


def _after(label: str) -> str:
    """「P001 作業：手順書の作成」→「手順書の作成」"""
    return label.split("：", 1)[-1]


def _self_study(learn: list[dict], kind: str) -> list[DraftSection]:
    """自己研鑽の見出し（実務とは別枠）。応募用は1つにまとめ、面談用は学習ごとに分けてリポジトリの解析を詳しく書く"""
    topics = [f for f in learn if f["ref"].startswith("learn:")]
    if not topics:
        return []
    if kind == "resume_apply":
        return [DraftSection(heading="自己研鑽（個人での学習・開発）", sentences=[
            _s(f"個人で{_after(f['label'])}に取り組みました。", f["ref"]) for f in topics[:3]])]
    out = []
    for t in topics:
        title = _after(t["label"])
        sents = [_s(f"個人で{title}に取り組みました。", t["ref"])]
        for r in (f for f in learn if f["label"].startswith(f"{t['label']} のリポジトリ")):
            # 説明文（「作ったもの：…。使った技術：…。」）の2つ目以降を、そのまま1文ずつ使う（台本用）
            sents += [_s(f"{part}。", r["ref"]) for part in r["text"].split("。")[1:] if part]
        out.append(DraftSection(heading=f"自己研鑽：{title}", sentences=sents))
    return out


def _related(role: str | None, groups: dict[str, list[dict]]) -> bool:
    """希望職種の言葉が、そのプロジェクトの事実に出てくるか（台本用の簡単な判定）"""
    if not role:
        return True
    words = _keywords(role)
    text = " ".join(f["text"] for fs in groups.values() for f in fs).lower()
    return any(w.lower() in text for w in words)


_IDEAL = ("求める", "人物像", "こんな方", "歓迎", "求めている")
_VALUES = ("価値観", "バリュー", "Value", "行動指針", "大切に", "ミッション", "Mission", "ビジョン")


_HEADINGS = _IDEAL + _VALUES + ("事業", "会社概要", "採用情報")


def _pick(lines: list[str], keys: tuple[str, ...]) -> list[str]:
    """見出しの行（キーワードを含む行）の次の行から、次の見出しまでの短い行を拾う"""
    out = []
    for i, ln in enumerate(lines):
        if any(k in ln for k in keys):
            for nxt in lines[i + 1:i + 4]:
                if any(k in nxt for k in _HEADINGS):
                    break  # 次の見出しに来たら終わり
                if 4 <= len(nxt) <= 40 and nxt not in out:
                    out.append(nxt)
    return out[:4]


def _company_sentence(ctx: dict) -> list[DraftSentence]:
    """企業研究があれば、その価値観・人物像に触れる締めの文（根拠は company:）"""
    c = ctx.get("company")
    if not c:
        return []
    p = c["profile"] or {}
    word = (p.get("values") or p.get("ideal_candidate") or [None])[0]
    if not word:
        return []
    return [_s(f"貴社が大切にされている「{word}」を、これまでの経験とともに実践したいと考えています。",
               c["ref"], aspiration=True)]


class DemoAgents:
    def __init__(self) -> None:
        self.round = 0

    # ---- ②企業研究 ----
    async def analyze(self, message: str, ctx: dict) -> CompanyAnalysis:
        await _wait()
        lines = [ln.strip() for ln in (ctx.get("page_text") or "").splitlines() if ln.strip()]
        # 会社名：ページのタイトル（貼り付けなら1行目）の「｜」より前。「株式会社」を含む言葉を優先
        head = (ctx.get("page_title") or (lines[0] if lines else "")).split("|")[0].split("｜")[0].strip()
        company = next((w for w in head.split() if "株式会社" in w), head)
        # 事業：「事業」を含む、文として書かれた行（見出しの「私たちの事業」は除く）
        business = next((ln for ln in lines if "事業" in ln and ln.endswith("。") and len(ln) <= 80), "")
        return CompanyAnalysis(
            company=company, business=business,
            ideal_candidate=_pick(lines, _IDEAL), values=_pick(lines, _VALUES),
        )

    # ---- ④ 書く ----
    async def write(self, message: str, ctx: dict) -> Draft:
        self.round += 1
        await _wait()
        first = self.round == 1
        facts, kind = ctx["facts"], ctx["kind"]
        groups = _by_project(facts)
        projects = ctx.get("projects") or []
        learn = [f for f in facts if f["kind"] == "learning"]
        all_tasks = [t for g in groups.values() for t in g.get("task", [])]
        all_achs = [a for g in groups.values() for a in g.get("ach", [])]

        if kind == "pr_motivation":
            job = ctx["job"] or {}
            pr = [_s(f"{_after(t['label'])}を担当し、着実に業務を進めてきました。", t["ref"]) for t in all_tasks[:3]]
            if first:
                pr.insert(0, _s(OVERCLAIM))
            else:
                pr += [_s(f"成果として、{_after(a['text'])}。", a["ref"]) for a in all_achs[:2]]
            need = (job.get("required_skills") or ["業務"])[0]
            mot = [_s(f"貴社の求人で求められている「{need}」は、これまでの経験と重なります。",
                      f"job:{job.get('id')}", *([all_tasks[0]["ref"]] if all_tasks else [])),
                   _s("これまでの経験を活かし、貴社のサービスの安定運用に貢献したいと考えています。", aspiration=True),
                   *_company_sentence(ctx)]
            if learn:
                pr.append(_s(f"個人でも{_after(learn[0]['label'])}に取り組み、学び続けています。", learn[0]["ref"]))
            return Draft(sections=[DraftSection(heading="自己PR", sentences=pr),
                                   DraftSection(heading="志望動機", sentences=mot)])

        # 職務経歴書（応募用・面談用）
        proj_refs = [f"proj:{p['id']}" for p in projects if f"proj:{p['id']}" in {f["ref"] for f in facts}]
        sections = [DraftSection(heading="職務要約", sentences=[
            _s(f"{len(projects)}件のプロジェクトに携わってきました。", *proj_refs[:3]),
        ])]
        for i, p in enumerate(projects):
            g = groups.get(p["id"], {})
            period = f"{p.get('startYm') or ''}〜{p.get('endYm') or '現在'}"
            detailed = kind == "resume_interview" and _related(ctx.get("role"), g)
            n_tasks = None if detailed else (1 if kind == "resume_interview" else 3)
            sents = [_s(f"{_after(t['label'])}を担当しました。", t["ref"]) for t in g.get("task", [])[:n_tasks]]
            tools = g.get("tool", [])
            if tools:
                sents.append(_s(f"使用技術：{'、'.join(_after(t['label']) for t in tools)}。", *[t["ref"] for t in tools]))
            if not first or detailed:
                # 成果は数字（metric_value）まで入っている説明文の方を使う
                sents += [_s(f"成果：{_after(a['text'])}。", a["ref"]) for a in g.get("ach", [])]
            if detailed:
                sents += [_s(f"エピソード：{_after(e['label'])}に取り組みました。", e["ref"]) for e in g.get("ep", [])]
            if first and i == 0:
                sents.append(_s(OVERCLAIM))
            if sents:
                sections.append(DraftSection(heading=f"{period} {p['title']}", project=p["id"], sentences=sents))
        all_tools = [t for g in groups.values() for t in g.get("tool", [])]
        if all_tools:
            sections.append(DraftSection(heading="活かせる経験・知識・技術", sentences=[
                _s(f"実務で使った技術：{'、'.join(_after(t['label']) for t in all_tools[:5])}。", *[t["ref"] for t in all_tools[:5]]),
            ]))
        sections += _self_study(learn, kind)
        if all_tasks:
            sections.append(DraftSection(heading="自己PR", sentences=[
                _s(f"{_after(all_tasks[0]['label'])}の経験を土台に、確実な運用を強みとしています。", all_tasks[0]["ref"]),
                _s("新しい環境でも、学び続ける姿勢で貢献したいと考えています。", aspiration=True),
                *_company_sentence(ctx),
            ]))
        return Draft(sections=sections)

    # ---- ⑤ 裏を取る ----
    async def check(self, message: str, ctx: dict) -> CheckResult:
        await _wait()
        checks = []
        for s in ctx["sentences"]:
            if s["problem"]:
                checks.append(SentenceCheck(id=s["id"], expression_level="誇張", verdict="削除", note="根拠が、ない。"))
            else:
                level = "解釈" if s.get("aspiration") else "事実"
                checks.append(SentenceCheck(id=s["id"], expression_level=level, verdict="OK"))
        return CheckResult(checks=checks)

    # ---- ⑤' 突き返す ----
    async def review(self, message: str, ctx: dict) -> Review:
        await _wait()
        if self.round == 1:
            used = {r for sec in ctx["sections"] for s in sec["sentences"] for r in s["facts"]}
            achs = [f["ref"] for f in ctx["facts"] if f["ref"].startswith("ach:") and f["ref"] not in used]
            comments = [ReviewComment(target="全体", comment="成果が書かれていない。事実にある成果を、作業の後ろに足すこと",
                                      facts=achs[:3])] if achs else []
            comments.append(ReviewComment(target="1-1", comment="職務要約が抽象的。強みを1つ、具体的な作業名で言い切ること"))
            return Review(satisfied=False, verdict_line="この数字じゃ、俺は動かない。", comments=comments)
        return Review(satisfied=True, verdict_line="よし、これなら会ってみたい。", comments=[])
