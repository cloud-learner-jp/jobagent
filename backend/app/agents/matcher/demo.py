"""
デモモードの採点（APIキーなしで画面の流れを確認するための台本）

LLM の代わりに、簡単なキーワード照合で求人を整理し、経歴DBの事実と突き合わせる。
結果は本物と同じ MatchResult の形で返すので、根拠の確認・保存の処理は本物と同じルールを通る。
"""
from __future__ import annotations

import asyncio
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
    for k in ("フルリモート", "リモート週3", "週1リモート", "原則出社", "ハイブリッド"):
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


async def demo_match(raw_text: str, facts: list[dict]) -> MatchResult:
    await asyncio.sleep(0.8)  # 本物の LLM の待ち時間に見せる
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

    score = check(job.required_skills, 60) + check(job.preferred_skills, 20) + 10  # 希望条件は未登録として10点
    hits = len(reasons)
    summary = (
        f"必須・歓迎のうち {hits} 項目に経歴の根拠あり"
        if hits else "経歴DBに根拠のある項目が見つからない"
    )
    return MatchResult(job=job, score=round(score), summary=summary, reasons=reasons[:5], gaps=gaps[:5])
