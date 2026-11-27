"""
求人 API（フェーズ2：手動で貼り付けた求人を、③マッチング担当が採点する）

  GET  /api/jobs                 … 求人の一覧（点数の高い順）
  GET  /api/jobs/samples         … デモ用の求人サンプル（架空）
  POST /api/jobs                 … 求人の本文を登録して採点（SSE で進み具合を流す）
  POST /api/jobs/{id}/score      … 採点し直す（経歴DBが育ったときなど。SSE）
  POST /api/jobs/{id}/feedback   … 👍👎 と理由
  POST /api/jobs/{id}/status     … 状態（検討中・応募済み など）を変える
"""
import asyncio
import json
from typing import AsyncIterator, Literal, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agents.matcher.runner import score_job
from app.agents.matcher.samples import SAMPLES
from app.db.session import SessionLocal
from app.schemas import JobItem, JobSample
from app.services import jobs
from app.services.jobs import JobError

router = APIRouter(prefix="/api/jobs")


# 採点の途中で、この秒数ごとに「まだ動いています」の合図（SSE のコメント行）を送る。
# 何も流れない時間が長いと、途中の中継（Next.js の rewrite、AWS の ALB など）が接続を切るため
KEEPALIVE_SECONDS = 10

# 実行中の採点（画面との接続が切れても、最後まで終えて保存するために参照を持っておく）
_running: set[asyncio.Task] = set()


def _sse(events: AsyncIterator[dict]) -> StreamingResponse:
    """イベントを SSE で流す。採点そのものは別のタスクで動かし、画面が離れても止めない"""
    queue: asyncio.Queue = asyncio.Queue()

    async def produce():
        try:
            async for ev in events:
                await queue.put(ev)
        finally:
            await queue.put(None)  # 終わりの印

    task = asyncio.create_task(produce())
    _running.add(task)
    task.add_done_callback(_running.discard)

    async def body():
        while True:
            try:
                ev = await asyncio.wait_for(queue.get(), timeout=KEEPALIVE_SECONDS)
            except asyncio.TimeoutError:
                yield ": keepalive\n\n"  # 「:」で始まる行は、画面側では無視される
                continue
            if ev is None:
                return
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        body(), media_type="text/event-stream",
        # no-transform：途中の中継に圧縮させない（圧縮されると、たまるまで届かない）
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@router.get("", response_model=list[JobItem], response_model_by_alias=True)
def list_jobs() -> list[JobItem]:
    with SessionLocal() as db:
        return [JobItem.model_validate(jobs.job_to_dict(j)) for j in jobs.list_jobs(db)]


@router.get("/samples", response_model=list[JobSample], response_model_by_alias=True)
def samples() -> list[JobSample]:
    return [JobSample(**s) for s in SAMPLES]


class CreateJobRequest(BaseModel):
    raw_text: str = Field(alias="rawText", min_length=20, max_length=20000)


@router.post("")
async def create_job(req: CreateJobRequest) -> StreamingResponse:
    try:
        with SessionLocal() as db:
            job_id = jobs.create_job(db, raw_text=req.raw_text).id
    except JobError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    async def events():
        yield {"type": "created", "jobId": job_id}
        async for ev in score_job(job_id):
            yield ev

    return _sse(events())


@router.post("/{job_id}/score")
async def rescore(job_id: str) -> StreamingResponse:
    with SessionLocal() as db:
        try:
            jobs.get_job(db, job_id)
        except JobError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e
    return _sse(score_job(job_id))


class FeedbackRequest(BaseModel):
    rating: Literal["up", "down"]
    reason: Optional[str] = Field(None, max_length=500)


@router.post("/{job_id}/feedback", response_model=JobItem, response_model_by_alias=True)
def feedback(job_id: str, req: FeedbackRequest) -> JobItem:
    with SessionLocal() as db:
        try:
            jobs.add_feedback(db, job_id, rating=req.rating, reason=req.reason)
            return JobItem.model_validate(jobs.job_to_dict(jobs.get_job(db, job_id)))
        except JobError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e


class StatusRequest(BaseModel):
    status: Literal["new", "reviewing", "drafting", "applied", "archived"]


@router.post("/{job_id}/status", response_model=JobItem, response_model_by_alias=True)
def status(job_id: str, req: StatusRequest) -> JobItem:
    with SessionLocal() as db:
        try:
            jobs.set_status(db, job_id, req.status)
            return JobItem.model_validate(jobs.job_to_dict(jobs.get_job(db, job_id)))
        except JobError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
