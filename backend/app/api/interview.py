"""
経歴インタビュー API

  POST /api/interview/chat   … メッセージを送り、エージェントの応答を SSE で受け取る
  GET  /api/interview/status … 今の動作モード（demo / anthropic / bedrock）
  GET  /api/factdb/projects  … 記録済みの経歴（画面右側のパネル用）
"""
import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agents.interviewer.runner import START_TOKEN, provider, stream_interview
from app.db.session import SessionLocal
from app.services import factdb

router = APIRouter(prefix="/api")


class ChatRequest(BaseModel):
    session_id: str = Field(alias="sessionId", min_length=8, max_length=64)
    message: str = Field(min_length=1, max_length=4000)


@router.post("/interview/chat")
async def chat(req: ChatRequest) -> StreamingResponse:
    # ユーザーの回答を、直前の質問（選択肢）に紐づけて履歴に残す
    if req.message != START_TOKEN:
        with SessionLocal() as db:
            factdb.record_answer(db, session_id=req.session_id, answer=req.message)

    async def sse():
        async for ev in stream_interview(req.session_id, req.message):
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        sse(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/interview/status")
def status() -> dict:
    return {"provider": provider()}


@router.get("/factdb/projects")
def projects() -> list[dict]:
    with SessionLocal() as db:
        return [factdb.project_to_dict(p) for p in factdb.list_projects(db)]
