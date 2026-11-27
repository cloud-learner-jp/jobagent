"""
デモモードの採点（APIキーなしで画面の流れを確認するための台本）

LLM の代わりに、簡単なキーワード照合で求人を整理し、経歴DBの事実と突き合わせる。
結果は本物と同じ MatchResult の形で返すので、根拠の確認・保存の処理は本物と同じルールを通る。
"""
from __future__ import annotations

import asyncio
import os
import re

from app.agents.matcher.runner import MatchGap, MatchReason, MatchResult, ParsedJob

# 求人の条件と経歴の事実を結びつけるキーワード（英字はそのまま、日本語は代表的な言葉）
_JA_KEYWORDS = ("運用", "監視", "障害", "手順書", "改善", "移行", "設計", "構築", "開発", "ネットワーク", "顧客", "提案")
_EN_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#.]{1,}")


def _keywords(text: str) -> set[str]:
    """条件の文から照合用のキーワードを取り出す。英字の製品名（AWS、Linux など）があればそれを使い、
    無ければ日本語の代表的な言葉（運用・障害 など）を使う"""
    words = {w.lower() for w in _EN_WORD.findall(text)}
    return words or {k for k in _JA_KEYWORDS if k in text}


def _section(text: str, start: str, stops: tuple[str, ...]) -> list[str]:
    """「■必須」のような見出しから、次の見出しまでの箇条書きを取り出す"""
    lines = text.splitlines()
    out, inside = [], False
    for line in lines:
        s = line.strip()
        if s.startswith("■") or s.startswith("【"):
            inside = start in s and not any(x in s for x in stops)
            continue
        if inside and s:
            out.append(s.lstrip("・-•* ").strip())
    return [x for x in out if x]


def _field(text: str, label: str) -> str:
    m = re.search(rf"{label}[：:]\s*(.+)", text)
    return m.group(1).strip() if m else ""


def parse(text: str) -> ParsedJob:
    first = next((s.strip() for s in text.splitlines() if s.strip()), "")
    m = re.match(r"【(.+?)】\s*(.*)", first)
    title, company = (m.group(1), m.group(2)) if m else (first[:40], "")
    location = _field(text, "勤務地")
    work_style = ""
    # 「原則出社、週1リモート」は出社が基本なので、原則出社を先に見る
    for k in ("フルリモート", "原則出社", "リモート週3", "週1リモート", "ハイブリッド"):
        if k in text:
            work_style = k
            break
    sal = re.search(r"(\d{3,4})\s*万円?\s*[〜~～-]\s*(\d{3,4})\s*万円", text)
    return ParsedJob(
        title=title,
        company=company,
        location=re.sub(r"（.*?）", "", location),
        work_style=work_style,
        employment_type=_field(text, "雇用形態"),
        salary_text=f"{sal.group(1)}〜{sal.group(2)}万円" if sal else "",
        salary_min=int(sal.group(1)) if sal else None,
        salary_max=int(sal.group(2)) if sal else None,
        required_skills=_section(text, "必須", ("歓迎",)),
        preferred_skills=_section(text, "歓迎", ()),
        summary=" ".join(_section(text, "仕事内容", ()))[:80],
    )


def _find(skill: str, facts: list[dict], kind: str) -> list[dict]:
    """条件に合う事実を探す。英字の製品名はどれか1つ一致すればよい。
    日本語の言葉だけのときは、言葉が2つ以上あれば2つ以上一致を求める
    （「運用改善を自ら提案」を「運用」だけで障害対応の作業に結びつけるような、ゆるい照合を防ぐ）"""
    keys = _keywords(skill)
    if not keys:
        return []
    english = any(k.isascii() for k in keys)
    need = 1 if english else min(2, len(keys))
    return [
        f for f in facts
        if f["kind"] == kind and sum(k in f["text"].lower() for k in keys) >= need
    ][:2]


def _job_work_style(job: ParsedJob) -> str:
    """求人の働き方を、設定画面の3択（フルリモート / リモート併用 / 出社）に寄せる"""
    w = job.work_style
    if "フルリモート" in w:
        return "フルリモート"
    if "原則出社" in w or not w:
        return "出社" if w else ""
    return "リモート併用" if "リモート" in w else "出社"


def check_conditions(job: ParsedJob, prefs: dict) -> tuple[float, list[MatchGap]]:
    """希望条件の点（最大20点）と、合わない点。希望が未登録なら10点"""
    from app.services.factdb import has_preferences

    if not prefs or not has_preferences(prefs):
        return 10, []
    checked, passed, gaps = 0, 0, []

    def judge(ok: bool, text: str) -> None:
        nonlocal checked, passed
        checked += 1
        if ok:
            passed += 1
        else:
            gaps.append(MatchGap(text=f"希望条件：{text}", kind="missing"))

    if prefs.get("salary_min") and job.salary_max:
        judge(job.salary_max >= prefs["salary_min"], f"年収の上限 {job.salary_max}万円 が希望（{prefs['salary_min']}万円〜）に届かない")
    style = _job_work_style(job)
    if prefs.get("work_styles") and style:
        judge(style in prefs["work_styles"], f"働き方（{job.work_style}）が希望に合わない")
    if prefs.get("locations") and job.location and style != "フルリモート":
        judge(any(loc in job.location for loc in prefs["locations"]), f"勤務地（{job.location}）が希望に合わない")
    if prefs.get("employment_types") and job.employment_type:
        judge(job.employment_type in prefs["employment_types"], f"雇用形態（{job.employment_type}）が希望に合わない")
    if not checked:
        return 10, []
    return 20 * passed / checked, gaps


async def demo_match(raw_text: str, facts: list[dict], prefs: dict | None = None) -> MatchResult:
    # 本物の LLM の待ち時間に見せる。MATCHER_DEMO_DELAY（秒）で長くして、長い採点の確認にも使える
    await asyncio.sleep(float(os.getenv("MATCHER_DEMO_DELAY") or 0.8))
    job = parse(raw_text)
    reasons: list[MatchReason] = []
    gaps: list[MatchGap] = []

    def check(skills: list[str], weight: float) -> float:
        if not skills:
            return weight / 2
        hit = 0
        for s in skills:
            usable = _find(s, facts, "usable")
            if usable:
                hit += 1
                reasons.append(MatchReason(text=f"「{s}」に合う経験：{usable[0]['label']}", facts=[f["ref"] for f in usable]))
                continue
            learning = _find(s, facts, "learning")
            vague = _find(s, facts, "vague")
            if learning:
                hit += 0.4
                gaps.append(MatchGap(text=f"「{s}」は実務経験なし（自己学習で補える）", kind="learning", facts=[f["ref"] for f in learning]))
            elif vague:
                gaps.append(MatchGap(text=f"「{s}」は経験が曖昧（推定の事実のみ）", kind="vague", facts=[f["ref"] for f in vague]))
            else:
                gaps.append(MatchGap(text=f"「{s}」の経験は経歴DBに見つからない", kind="missing"))
        return weight * hit / len(skills)

    cond_score, cond_gaps = check_conditions(job, prefs or {})
    score = check(job.required_skills, 60) + check(job.preferred_skills, 20) + cond_score
    gaps = cond_gaps + gaps  # 希望条件に合わない点を先に出す
    hits = len(reasons)
    summary = (
        f"必須・歓迎のうち {hits} 項目に経歴の根拠あり"
        if hits else "経歴DBに根拠のある項目が見つからない"
    )
    return MatchResult(job=job, score=round(score), summary=summary, reasons=reasons[:5], gaps=gaps[:5])
