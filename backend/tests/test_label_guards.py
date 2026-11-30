"""ラベルを勝手に上げないためのルールのテスト（LLM は呼ばない。データはすべて架空）

1. 選択肢から選んだ回答（source=ai_suggested）は「確定」にせず「想起」まで
2. 保存し直しで、ラベルを指定しなければ変えない（以前は初期値の確定で上書きしていた）
3. 同じツールでラベルの指定を続けて2回まちがえたら、その発言では保存させない
"""
from __future__ import annotations

import json

import pytest
from sqlalchemy import select

from app.agents.interviewer import tools as interviewer_tools
from app.db.models import Achievement, LabelChange, Task
from app.services import factdb

SESSION = "test-guards"


@pytest.fixture
def tools(session_factory, monkeypatch):
    monkeypatch.setattr(interviewer_tools, "SessionLocal", session_factory)
    interviewer_tools.reset_turn(SESSION)
    return {t.tool_name: t for t in interviewer_tools.build_tools(SESSION)}


@pytest.fixture
def project(db):
    return factdb.upsert_project(db, title="架空のログ監視案件")


def _call(tools, name, **kw) -> dict:
    return json.loads(tools[name](**kw))


# ---- 1. 選択肢から選んだ回答は想起まで ------------------------------------
def test_cap_confidence():
    assert factdb.cap_confidence("confirmed", "ai_suggested") == "recalled"
    assert factdb.cap_confidence("confirmed", "memory") == "confirmed"
    assert factdb.cap_confidence("estimated", "ai_suggested") == "estimated"
    assert factdb.cap_confidence(None, "ai_suggested") is None


def test_factdb_caps_every_kind(db, project):
    t = factdb.add_task(db, project_id=project.id, description="ログの確認", confidence="confirmed", source="ai_suggested")
    pt = factdb.add_tool_usage(db, project_id=project.id, tool_name="Grafana", confidence="confirmed",
                               source="ai_suggested")
    a = factdb.add_achievement(db, project_id=project.id, description="確認時間の短縮", source="ai_suggested")
    p = factdb.upsert_project(db, title="架空の別案件", confidence="confirmed", source="ai_suggested")
    assert (t.confidence, pt.confidence, a.confidence, p.confidence) == ("recalled",) * 4
    # 本人の言葉なら確定のまま
    t2 = factdb.add_task(db, project_id=project.id, description="手順書の更新", confidence="confirmed", source="memory")
    assert t2.confidence == "confirmed"


def test_update_task_caps_with_existing_source(db, project):
    t = factdb.add_task(db, project_id=project.id, description="ログの確認", confidence="recalled", source="ai_suggested")
    factdb.update_task(db, task_id=t.id, confidence="confirmed")
    assert t.confidence == "recalled"
    # 資料で確かめた（source を document にした）なら確定にできる
    factdb.update_task(db, task_id=t.id, confidence="confirmed", source="document")
    assert t.confidence == "confirmed"


def test_project_update_field_label_is_capped(db, project):
    # 選択肢から選んだ期間を「確定」で渡しても、期間のラベルは想起
    factdb.upsert_project(db, project_id=project.id, start_ym="2021-04", period_confidence="confirmed",
                          source="ai_suggested")
    assert factdb.project_to_dict(project)["periodConfidence"] == "recalled"


def test_manual_relabel_is_not_capped(db, project):
    t = factdb.add_task(db, project_id=project.id, description="ログの確認", confidence="confirmed", source="ai_suggested")
    factdb.relabel_fact(db, kind="task", entity_id=str(t.id), confidence="confirmed")
    assert t.confidence == "confirmed"  # 本人が画面から直すときは上げられる


def test_tool_marks_capped_chip_and_tells_llm(tools, db, project):
    out = _call(tools, "save_task", project_id=project.id, description="ログの確認",
                confidence="confirmed", source="ai_suggested")
    assert out["ui"]["confidence"] == "recalled"
    assert out["ui"]["relabeled"] == {"field": "confidence", "rejected": "confirmed", "saved": "recalled",
                                      "savedLabel": "想起", "reason": "ai_suggested"}
    assert "recalled で保存しました" in out["result"]["note"]
    db.expire_all()
    notes = [c.note or "" for c in db.scalars(select(LabelChange)) if c.entity_type == "task"]
    assert any("ai_suggested" in n for n in notes)


def test_tool_no_mark_when_not_capped(tools, project):
    out = _call(tools, "save_task", project_id=project.id, description="ログの確認",
                confidence="recalled", source="ai_suggested")
    assert out["ui"]["relabeled"] is None and "note" not in out["result"]


# ---- 2. 保存し直しでラベルを勝手に上げない ----------------------------------
def test_resave_tool_keeps_label_when_not_given(tools, db, project):
    _call(tools, "save_tool_usage", project_id=project.id, tool_name="Grafana",
          confidence="recalled", source="ai_suggested")
    out = _call(tools, "save_tool_usage", project_id=project.id, tool_name="Grafana", usage_detail="ダッシュボードの閲覧")
    assert out["ui"]["confidence"] == "recalled" and out["ui"]["source"] == "ai_suggested"
    # はっきり指定されれば変わる（資料で確かめた）
    out = _call(tools, "save_tool_usage", project_id=project.id, tool_name="Grafana",
                confidence="confirmed", source="document")
    assert out["ui"]["confidence"] == "confirmed"


def test_new_facts_default_to_confirmed_memory(tools, db, project):
    _call(tools, "save_task", project_id=project.id, description="ログの確認")
    _call(tools, "save_achievement", project_id=project.id, description="確認時間の短縮")
    db.expire_all()
    t = db.scalars(select(Task)).one()
    a = db.scalars(select(Achievement)).one()
    assert (t.confidence, t.source, a.confidence, a.source) == ("confirmed", "memory", "confirmed", "memory")


# ---- 3. 言い直しの上限 -----------------------------------------------------
def test_two_rejects_in_a_row_lock_the_tool(tools, db, project):
    first = _call(tools, "save_task", project_id=project.id, description="ログの確認", confidence="maybe")
    assert "保存できません" not in first["error"]
    second = _call(tools, "save_task", project_id=project.id, description="ログの確認", confidence="probably")
    assert "保存できません" in second["error"] and "本人に確からしさ" in second["error"]
    # 正しい値でも、この発言では保存させない
    third = _call(tools, "save_task", project_id=project.id, description="ログの確認", confidence="recalled")
    assert "保存できません" in third["error"]
    db.expire_all()
    assert db.scalars(select(Task)).first() is None
    # 別のツールは使える
    assert "ui" in _call(tools, "save_achievement", project_id=project.id, description="確認時間の短縮")
    # 次の発言では保存できる
    interviewer_tools.reset_turn(SESSION)
    assert "ui" in _call(tools, "save_task", project_id=project.id, description="ログの確認", confidence="recalled")


def test_success_resets_the_count(tools, project):
    # 1件目：断られて言い直し → 保存。2件目：また1回断られても止まらない
    _call(tools, "save_tool_usage", project_id=project.id, tool_name="Grafana", confidence="maybe")
    assert "ui" in _call(tools, "save_tool_usage", project_id=project.id, tool_name="Grafana", confidence="recalled")
    second = _call(tools, "save_tool_usage", project_id=project.id, tool_name="Loki", confidence="sure")
    assert "保存できません" not in second["error"]
    assert "ui" in _call(tools, "save_tool_usage", project_id=project.id, tool_name="Loki", confidence="recalled")
