"""インタビュー担当の save_project ツールのテスト（LLM は呼ばない）。

ツールの既定値が更新時にラベルを上書きしないこと、
ラベルを据え置いたときに LLM 向けの note を返すことを確かめる。
"""
from __future__ import annotations

import json

import pytest

from app.agents.interviewer import tools as interviewer_tools
from app.services import factdb


@pytest.fixture
def save_project(session_factory, monkeypatch):
    # ツールが使う DB を、テスト用のメモリDB に差し替える
    monkeypatch.setattr(interviewer_tools, "SessionLocal", session_factory)
    tools = {t.tool_name: t for t in interviewer_tools.build_tools("test-session")}
    return tools["save_project"]


def test_tool_update_does_not_reset_labels(save_project, db):
    p = factdb.upsert_project(
        db, title="架空の案件", confidence="estimated", source="document",
    )
    # project_id と人数だけ渡す（confidence / source は既定値のまま）
    out = json.loads(save_project(project_id=p.id, team_size=5))
    db.refresh(p)
    assert out["result"]["project_id"] == p.id
    assert p.team_size == 5
    # 既定値の confirmed / memory で上書きされていない
    assert (p.confidence, p.source) == ("estimated", "document")


def test_tool_reports_kept_confidence(save_project, db):
    p = factdb.upsert_project(db, title="架空の案件", source="document")
    out = json.loads(save_project(project_id=p.id, team_size=30, confidence="recalled"))
    assert "note" in out["result"]
    assert out["ui"]["confidence"] == "confirmed"   # 画面にも「確定」のまま表示される
