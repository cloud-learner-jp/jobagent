"""ラベルの選び直しを本人に見せ、画面から直せることのテスト（LLM は呼ばない。データはすべて架空）

- AI が決まっていない値を渡して断られ、選び直して保存したら、保存チップに印（relabeled）が付き、記録が残る
- 本人が画面からラベルを直すと、DB に反映され、手動修正として記録が残る
"""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.agents.interviewer import tools as interviewer_tools
from app.api import interview as interview_api
from app.db.models import LabelChange, ProjectTool, Task
from app.main import app
from app.services import factdb

SESSION = "test-session"


@pytest.fixture
def tools(session_factory, monkeypatch):
    monkeypatch.setattr(interviewer_tools, "SessionLocal", session_factory)
    interviewer_tools.reset_turn(SESSION)
    return {t.tool_name: t for t in interviewer_tools.build_tools(SESSION)}


@pytest.fixture
def project(db):
    return factdb.upsert_project(db, title="架空の監視運用案件")


def _call(tools, name, **kw) -> dict:
    return json.loads(tools[name](**kw))


def _changes(db) -> list[LabelChange]:
    db.expire_all()
    return list(db.scalars(select(LabelChange).order_by(LabelChange.id)))


def test_rejected_label_then_retry_is_marked(tools, db, project):
    bad = _call(tools, "save_task", project_id=project.id, description="アラートの一次対応", confidence="maybe")
    assert "error" in bad and "maybe" in bad["error"]
    assert db.scalars(select(Task)).first() is None              # 断ったときは何も保存しない

    ok = _call(tools, "save_task", project_id=project.id, description="アラートの一次対応", confidence="recalled")
    ui = ok["ui"]
    assert ui["entityId"] == str(ok["result"]["task_id"])
    assert ui["relabeled"] == {"field": "confidence", "rejected": "maybe", "saved": "recalled", "savedLabel": "想起",
                               "reason": "invalid"}
    note = [c.note for c in _changes(db) if c.entity_type == "task"]
    assert any("maybe" in (n or "") and "recalled" in (n or "") for n in note)

    # 印は1回だけ（次の保存には付かない）
    again = _call(tools, "save_task", project_id=project.id, description="手順書の更新", confidence="confirmed")
    assert again["ui"]["relabeled"] is None


def test_rejected_source_is_marked_on_tool(tools, db, project):
    _call(tools, "save_tool_usage", project_id=project.id, tool_name="CloudWatch", source="guess")
    ok = _call(tools, "save_tool_usage", project_id=project.id, tool_name="CloudWatch",
               confidence="recalled", source="ai_suggested")
    assert ok["ui"]["entityId"].startswith(f"{project.id}:")
    assert ok["ui"]["relabeled"]["field"] == "source" and ok["ui"]["relabeled"]["saved"] == "ai_suggested"


def test_other_errors_and_new_turn_do_not_mark(tools, db, project):
    # ラベル以外の誤り（存在しないプロジェクト）は、選び直しではない
    _call(tools, "save_task", project_id="P999", description="x")
    assert _call(tools, "save_task", project_id=project.id, description="x")["ui"]["relabeled"] is None
    # 前の発言で断った値は、次の発言に持ち越さない
    _call(tools, "save_achievement", project_id=project.id, description="y", confidence="sure")
    interviewer_tools.reset_turn(SESSION)
    assert _call(tools, "save_achievement", project_id=project.id, description="y")["ui"]["relabeled"] is None


def test_relabel_fact_manual_change_is_logged(db, project):
    t = factdb.add_task(db, project_id=project.id, description="障害報告書の作成", confidence="confirmed")
    assert factdb.relabel_fact(db, kind="task", entity_id=str(t.id), confidence="estimated") == "estimated"
    db.refresh(t)
    assert t.confidence == "estimated"                           # 下げることもできる（本人の判断）
    last = _changes(db)[-1]
    assert (last.trigger, last.old_confidence, last.new_confidence) == ("manual", "confirmed", "estimated")
    assert factdb.fact_confidence(db, "task", str(t.id)) == "estimated"
    assert factdb.manually_relabeled(db, "task", str(t.id))


def test_relabel_fact_rejects_bad_input(db, project):
    with pytest.raises(factdb.FactDbError):
        factdb.relabel_fact(db, kind="task", entity_id="999", confidence="confirmed")
    with pytest.raises(factdb.FactDbError):
        factdb.relabel_fact(db, kind="job", entity_id="1", confidence="confirmed")
    with pytest.raises(factdb.FactDbError):
        factdb.relabel_fact(db, kind="project", entity_id=project.id, confidence="maybe")


def test_relabel_api_for_tool(monkeypatch, session_factory, db, project):
    monkeypatch.setattr(interview_api, "SessionLocal", session_factory)
    pt = factdb.add_tool_usage(db, project_id=project.id, tool_name="Zabbix", confidence="confirmed",
                               source="ai_suggested")
    client = TestClient(app)
    url = f"/api/factdb/facts/tool/{project.id}:{pt.tool_id}/label"
    r = client.put(url, json={"confidence": "recalled", "sessionId": SESSION})
    assert r.status_code == 200
    assert r.json() == {"kind": "tool", "entityId": f"{project.id}:{pt.tool_id}",
                        "confidence": "recalled", "confidenceLabel": "想起"}
    db.expire_all()
    assert db.get(ProjectTool, (project.id, pt.tool_id)).confidence == "recalled"
    assert client.put(url, json={"confidence": "maybe"}).status_code == 422
    assert client.put(f"/api/factdb/facts/task/999/label", json={"confidence": "recalled"}).status_code == 404


def test_new_tool_without_category_can_be_saved(tools, project):
    """以前は category を省くと、空文字が DB の CHECK 制約に通らずエラーになっていた"""
    ok = _call(tools, "save_tool_usage", project_id=project.id, tool_name="Mackerel")
    assert "error" not in ok and ok["ui"]["kind"] == "tool"


def test_history_shows_current_label_and_reviewed(monkeypatch, session_factory, db, project):
    """保存した会話を戻すとき、チップは今のラベルで出し、本人が直したものは「確認済み」にする"""
    t = factdb.add_task(db, project_id=project.id, description="定期メンテナンス作業", confidence="recalled")
    other = factdb.add_task(db, project_id=project.id, description="障害報告書の作成", confidence="recalled")
    factdb.relabel_fact(db, kind="task", entity_id=str(t.id), confidence="estimated")
    chip = lambda tid: {"type": "saved", "kind": "task", "label": "x", "confidence": "recalled",  # noqa: E731
                        "confidenceLabel": "想起", "projectId": project.id, "entityId": str(tid)}
    history = [{"role": "assistant", "text": "", "choices": None,
                "saved": [chip(t.id), chip(other.id), {**chip(0), "entityId": None}]}]
    monkeypatch.setattr(interview_api, "SessionLocal", session_factory)
    monkeypatch.setattr(interview_api, "provider", lambda: "anthropic")
    monkeypatch.setattr(interview_api, "load_history", lambda _sid: history)
    saved = TestClient(app).get(f"/api/interview/sessions/{SESSION}/messages").json()["messages"][0]["saved"]
    assert (saved[0]["confidence"], saved[0]["confidenceLabel"], saved[0]["reviewed"]) == ("estimated", "推定", True)
    assert (saved[1]["confidence"], saved[1]["reviewed"]) == ("recalled", False)
    assert "reviewed" not in saved[2]                            # 古い記録（ID 無し）はそのまま
