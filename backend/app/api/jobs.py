"""
求人 API（フェーズ2：手動で貼り付けた求人を、③マッチング担当が採点する）

  GET  /api/jobs                 … 求人の一覧（点数の高い順）
  GET  /api/jobs/samples         … デモ用の求人サンプル（架空）
  POST /api/jobs                 … 求人の本文を登録して採点（SSE で進み具合を流す）
  POST /api/jobs/{id}/score      … 採点し直す（経歴DBが育ったときなど。SSE）
  POST /api/jobs/{id}/feedback   … 👍👎 と理由
  POST /api/jobs/{id}/status     … 状態（検討中・応募済み など）を変える
"""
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


def _sse(events: AsyncIterator[dict]) -> StreamingResponse:
    async def body():
        async for ev in events:
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        body(), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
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
