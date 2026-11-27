"""
③マッチング担当（＋②解析の最小版）の実行

1件の求人につき LLM を **1回だけ** 呼ぶ（構造化出力：求人の整理と採点を1つの JSON で受け取る）。
エージェントのループ（ツール呼び出し → 結果を渡してもう一度呼ぶ）を使わないので、呼び出しは1回で済む。
採点し直すときも、保存済みの本文から同じく1回で整理し直す。

画面（SSE）に送るイベント:
  {"type": "created", "jobId": "J001"}                      … 求人を登録した（新規のときだけ）
  {"type": "status", "step": "reading" | "checking", "message": "..."}  … 進み具合
  {"type": "job", "job": {...}}                             … 採点済みの求人（schemas.JobItem の形）
  {"type": "error", "message": "..."}
  {"type": "done"}
"""
from __future__ import annotations

from typing import AsyncIterator, Literal, Optional

from pydantic import BaseModel, Field

from app.agents.llm import build_model, env_int, model_name, provider
from app.agents.matcher.prompts import SYSTEM_PROMPT, build_user_message
from app.db.session import SessionLocal
from app.schemas import JobItem
from app.services import factdb, jobs


# ---- LLM に返してもらう形（Pydantic → JSON Schema に変換されて LLM に渡る） ----
class ParsedJob(BaseModel):
    title: str = Field("", description="職種名")
    company: str = Field("", description="会社名")
    location: str = Field("", description="勤務地")
    work_style: str = Field("", description="働き方（例：フルリモート、リモート週3、原則出社）")
    employment_type: str = Field("", description="雇用形態")
    salary_text: str = Field("", description="年収の表記（本文のまま短く）")
    salary_min: Optional[int] = Field(None, description="年収の下限（万円）")
    salary_max: Optional[int] = Field(None, description="年収の上限（万円）")
    required_skills: list[str] = Field(default_factory=list, description="必須の条件")
    preferred_skills: list[str] = Field(default_factory=list, description="歓迎の条件")
    summary: str = Field("", description="仕事内容の要約（80文字程度）")


class MatchReason(BaseModel):
    text: str = Field(description="合う理由（1文）")
    facts: list[str] = Field(description="根拠の事実の参照ID（例：task:12, tool:P001:3）。1つ以上必須")


class MatchGap(BaseModel):
    text: str = Field(description="足りない点（1文）")
    kind: Literal["missing", "learning", "vague"] = Field(description="missing=経験なし / learning=自己学習で補える / vague=推定の事実しかない")
    facts: list[str] = Field(default_factory=list, description="learning なら learn:、vague なら vague: の参照ID")


class MatchResult(BaseModel):
    """求人の整理と採点の結果"""

    job: ParsedJob
    score: int = Field(ge=0, le=100, description="マッチ度 0〜100")
    summary: str = Field(description="一言の評価（40文字程度）")
    reasons: list[MatchReason] = Field(description="合う理由（根拠付き。多くても5つ）")
    gaps: list[MatchGap] = Field(description="足りない点（多くても5つ）")


async def _call_llm(user_message: str) -> MatchResult:
    """LLM を1回呼んで、MatchResult の形で受け取る"""
    model = build_model(env_int("MATCHER_MAX_TOKENS", 4000))
    messages = [{"role": "user", "content": [{"text": user_message}]}]
    result: Optional[MatchResult] = None
    async for ev in model.structured_output(MatchResult, messages, system_prompt=SYSTEM_PROMPT):
        if "output" in ev:
            result = ev["output"]
    if result is None:
        raise RuntimeError("採点結果を受け取れませんでした")
    return result


async def score_job(job_id: str) -> AsyncIterator[dict]:
    """求人を整理・採点して保存し、進み具合のイベントを流す"""
    try:
        with SessionLocal() as db:
            job = jobs.get_job(db, job_id)
            raw_text = job.raw_text
            facts = factdb.matching_facts(db)
            desired = factdb.desired_conditions(db)
            prefs = factdb.get_preferences(db)
            feedback = jobs.recent_feedback(db)

        yield {"type": "status", "step": "reading", "message": "求人を読んで、経歴DBと照らし合わせています"}
        if provider() == "demo":
            from app.agents.matcher.demo import demo_match

            result = await demo_match(raw_text, facts, prefs)
        else:
            result = await _call_llm(
                build_user_message(raw_text=raw_text, facts=facts, desired=desired, feedback=feedback)
            )

        yield {"type": "status", "step": "checking", "message": "理由の根拠を経歴DBで確かめています"}
        with SessionLocal() as db:
            job = jobs.get_job(db, job_id)
            jobs.update_parsed(db, job, result.job.model_dump())
            jobs.save_match(
                db, job,
                score=result.score,
                summary=result.summary,
                reasons=[r.model_dump() for r in result.reasons],
                gaps=[g.model_dump() for g in result.gaps],
                model=model_name(),
            )
            # 画面と同じ形（camelCase の JobItem）にして送る
            item = JobItem.model_validate(jobs.job_to_dict(jobs.get_job(db, job_id)))
            yield {"type": "job", "job": item.model_dump(mode="json", by_alias=True)}
    except Exception as e:  # 画面にエラーを表示できるように
        yield {"type": "error", "message": f"{type(e).__name__}: {e}"}
    yield {"type": "done"}
