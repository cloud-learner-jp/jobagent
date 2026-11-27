"""
応募書類 API（フェーズ3：④書類作成 → ⑤事実確認 → ⑤'採用担当役 の掛け合い）

  GET  /api/documents          … 書類の一覧（新しい順）
  GET  /api/documents/{id}     … 書類1件（仕上がりの文と根拠）
  POST /api/documents          … 書類を作る（SSE で掛け合いの様子を流す）
  GET  /api/documents/{id}/export?format=docx|pdf … Word・PDF で書き出す（ダウンロード）
"""
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import Field

from app.agents.documents.runner import write_document
from app.api.sse import sse_response
from app.db.session import SessionLocal
from app.schemas import CamelModel, DocKind, DocumentItem
from app.services import documents, export
from app.services.documents import DocumentError

router = APIRouter(prefix="/api/documents")


class CreateDocumentRequest(CamelModel):
    kind: DocKind
    job_id: Optional[str] = Field(None, pattern=r"^[A-Za-z0-9_-]+$")
    target_role: Optional[str] = Field(None, max_length=200)   # 未指定なら希望条件の希望職種
    # 応募先企業の公式サイト（1ページだけ読む。求人サイトは不可）か、そのページの本文の貼り付け
    company_url: Optional[str] = Field(None, max_length=500)
    company_text: Optional[str] = Field(None, max_length=30_000)


@router.get("", response_model=list[DocumentItem], response_model_by_alias=True)
def list_documents() -> list[DocumentItem]:
    with SessionLocal() as db:
        return [DocumentItem.model_validate(documents.document_to_dict(d)) for d in documents.list_documents(db)]


@router.get("/{doc_id}", response_model=DocumentItem, response_model_by_alias=True)
def get_document(doc_id: str) -> DocumentItem:
    with SessionLocal() as db:
        try:
            return DocumentItem.model_validate(documents.document_to_dict(documents.get_document(db, doc_id)))
        except DocumentError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e


@router.post("")
async def create_document(req: CreateDocumentRequest) -> StreamingResponse:
    try:
        with SessionLocal() as db:
            doc_id = documents.create_document(
                db, kind=req.kind, job_id=req.job_id, role=req.target_role,
                company_url=req.company_url, company_text=req.company_text,
            ).id
    except DocumentError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e

    async def events():
        yield {"type": "created", "documentId": doc_id}
        async for ev in write_document(doc_id):
            yield ev

    return sse_response(events())


MEDIA_TYPES = {
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}


@router.get("/{doc_id}/export")
def export_document(doc_id: str, format: Literal["docx", "pdf"] = "docx") -> Response:
    with SessionLocal() as db:
        try:
            data = export.load(db, doc_id)
        except export.ExportError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e
    body = export.to_docx(data) if format == "docx" else export.to_pdf(data)
    return Response(
        content=body, media_type=MEDIA_TYPES[format],
        headers={"Content-Disposition": export.content_disposition(export.filename(data, format))},
    )
