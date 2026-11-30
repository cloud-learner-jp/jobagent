"""
経歴インタビュー API

  POST /api/interview/chat   … メッセージを送り、エージェントの応答を SSE で受け取る
  GET  /api/interview/sessions/{id}/messages … 保存した会話（再起動・再読み込みの後に、画面を続きから出す）
  GET  /api/interview/status … 今の動作モード（demo / anthropic / bedrock）
  GET  /api/factdb/projects  … 記録済みの経歴（画面右側のパネル用）
  PUT  /api/factdb/facts/{kind}/{entity_id}/label … 本人が画面からラベルを直す（AI を通さない）
"""
import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.agents.interviewer.runner import START_TOKEN, load_history, provider, stream_interview
from app.db.session import SessionLocal
from app.schemas import FactLabelUpdate, FactLabelUpdated
from app.services import factdb

router = APIRouter(prefix="/api")


class ChatRequest(BaseModel):
    # 会話の保存ファイルの名前に使うので、英数字と - _ だけ
    session_id: str = Field(alias="sessionId", min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    message: str = Field(min_length=1, max_length=4000)


@router.post("/interview/chat")
async def chat(req: ChatRequest) -> StreamingResponse:
    # ユーザーの回答を、直前の質問（選択肢）に紐づけて履歴に残す
    answered_log_id = None
    if req.message != START_TOKEN:
        with SessionLocal() as db:
            answered_log_id = factdb.record_answer(db, session_id=req.session_id, answer=req.message)

    async def sse():
        # このターン（＝この回答）で保存された事実のラベルを集めておく
        saved_confidences: list[str] = []
        async for ev in stream_interview(req.session_id, req.message):
            if ev.get("type") == "saved" and ev.get("confidence"):
                saved_confidences.append(ev["confidence"])
            yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

        # 応答を流し終えたら、回答の結果ラベルを履歴に書き戻す（⑦改善担当の学習材料）
        if answered_log_id is not None and saved_confidences:
            with SessionLocal() as db:
                factdb.set_resulting_confidence(
                    db, log_id=answered_log_id, confidences=saved_confidences
                )

    return StreamingResponse(
        sse(),
        media_type="text/event-stream",
        # no-transform：途中の中継（Next.js の rewrite など）に圧縮させない。圧縮されると、たまるまで届かない
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@router.get("/interview/sessions/{session_id}/messages")
def session_messages(session_id: str) -> dict:
    """保存した会話を、画面の発言の一覧で返す。無ければ 404（画面は新しく始める）"""
    if provider() == "demo":
        raise HTTPException(status_code=404, detail="デモモードでは会話を保存しません")
    history = load_history(session_id)
    if not history:
        raise HTTPException(status_code=404, detail="会話が見つかりません")
    # 保存チップは、保存したときのラベルではなく今のラベルで出す（あとで画面から直したものを反映する）
    with SessionLocal() as db:
        for m in history:
            for s in m.get("saved") or []:
                if s.get("entityId"):
                    now = factdb.fact_confidence(db, s["kind"], s["entityId"])
                    if now:
                        s["confidence"], s["confidenceLabel"] = now, factdb.CONF_LABEL[now]
                    s["reviewed"] = factdb.manually_relabeled(db, s["kind"], s["entityId"])
    return {"messages": history}


@router.get("/interview/status")
def status() -> dict:
    return {"provider": provider()}


@router.get("/factdb/projects")
def projects() -> list[dict]:
    with SessionLocal() as db:
        return [factdb.project_to_dict(p) for p in factdb.list_projects(db)]


@router.put("/factdb/facts/{kind}/{entity_id}/label", response_model=FactLabelUpdated, response_model_by_alias=True)
def relabel(kind: str, entity_id: str, req: FactLabelUpdate) -> FactLabelUpdated:
    """本人が画面からラベルを直す。label_changes に手動修正として残る"""
    with SessionLocal() as db:
        try:
            conf = factdb.relabel_fact(db, kind=kind, entity_id=entity_id, confidence=req.confidence,
                                       session_id=req.session_id)
        except factdb.FactDbError as e:
            raise HTTPException(status_code=404 if "見つかりません" in str(e) else 422, detail=str(e)) from e
    return FactLabelUpdated(kind=kind, entity_id=entity_id, confidence=conf,
                            confidence_label=factdb.CONF_LABEL[conf])
