"""応募書類の書き出し（Word・PDF）のテスト。すべて架空の人物のデータ

- 表題・日付・氏名・見出し・本文が入り、根拠の参照IDは入らない
- 仕上がっていない書類は書き出さない
- API：ファイル名（日本語）とファイルの種類
"""
from __future__ import annotations

import io
from datetime import datetime

import pytest
from docx import Document as WordDocument
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.api import documents as documents_api
from app.db.models import Profile
from app.main import app
from app.services import documents, export, factdb


@pytest.fixture
def done_doc(db):
    """仕上がった職務経歴書（面談用）"""
    db.add(Profile(id=1, name="架空 太郎"))
    p = factdb.upsert_project(db, title="架空商事のAWS運用", start_ym="2022-04")
    t = factdb.add_task(db, project_id=p.id, description="障害対応の一次切り分け")
    db.commit()
    doc = documents.create_document(db, kind="resume_interview")
    facts = documents.document_facts(db)
    sections = [
        {"heading": "職務要約", "project": None, "sentences": [
            {"text": "AWS の運用に携わってきました。", "facts": [f"proj:{p.id}"]},
            {"text": "障害対応を担当しました。", "facts": [f"task:{t.id}"]}]},
        {"heading": "2022-04〜現在 架空商事のAWS運用", "project": p.id, "sentences": [
            {"text": "障害対応の一次切り分けを担当しました。", "facts": [f"task:{t.id}"]}]},
    ]
    return documents.finalize(db, doc, sections, {}, facts, "test")


def test_docx_has_title_name_and_text_without_refs(db, done_doc):
    data = export.load(db, done_doc.id, now=datetime(2026, 11, 28, 10, 0))
    w = WordDocument(io.BytesIO(export.to_docx(data)))
    text = "\n".join(p.text for p in w.paragraphs)
    assert text.startswith("職務経歴書\n2026年11月28日現在\n氏名　架空 太郎")
    assert "AWS の運用に携わってきました。障害対応を担当しました。" in text   # 段落
    bullets = [p.text for p in w.paragraphs if p.style.name == "List Bullet"]
    assert bullets == ["障害対応の一次切り分けを担当しました。"]           # プロジェクトは箇条書き
    assert "task:" not in text and "proj:" not in text


def test_pdf_has_japanese_text(db, done_doc):
    pdf = export.to_pdf(export.load(db, done_doc.id))
    assert pdf.startswith(b"%PDF-")
    text = "".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)
    assert "職務経歴書" in text and "障害対応の一次切り分けを担当しました。" in text
    assert "task:" not in text


def test_unfinished_document_is_not_exported(db, done_doc):
    doc = documents.create_document(db, kind="resume_apply")   # 作成中のまま
    with pytest.raises(export.ExportError):
        export.load(db, doc.id)


def test_export_api_returns_file_with_japanese_name(monkeypatch, session_factory, done_doc):
    monkeypatch.setattr(documents_api, "SessionLocal", session_factory)
    client = TestClient(app)
    r = client.get(f"/api/documents/{done_doc.id}/export?format=pdf")
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert "filename*=UTF-8''D001_%E8%81%B7" in r.headers["content-disposition"]   # 「職…」
    r = client.get(f"/api/documents/{done_doc.id}/export?format=docx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert client.get(f"/api/documents/{done_doc.id}/export?format=txt").status_code == 422
