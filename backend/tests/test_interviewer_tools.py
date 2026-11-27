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
def tools(session_factory, monkeypatch):
    # ツールが使う DB を、テスト用のメモリDB に差し替える
    monkeypatch.setattr(interviewer_tools, "SessionLocal", session_factory)
    return {t.tool_name: t for t in interviewer_tools.build_tools("test-session")}


@pytest.fixture
def save_project(tools):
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


def test_saved_event_carries_initiative(tools, db):
    """画面のアバターが「自主提案」に反応できるよう、saved イベントに initiative を載せる"""
    p = factdb.upsert_project(db, title="架空の案件")
    out = json.loads(tools["save_task"](project_id=p.id, description="手順書の改善", initiative="自主提案"))
    assert out["ui"]["initiative"] == "自主提案"
    out = json.loads(tools["update_task"](task_id=out["result"]["task_id"], ownership="主担当"))
    assert out["ui"]["initiative"] == "自主提案"


def test_recall_choices_always_end_with_dont_remember(tools):
    """思い出すヒントには、必ず最後に「覚えていない」が付く（選ばされて推測が事実になるのを防ぐ）"""
    out = json.loads(tools["offer_choices"](question="監視ツールは？", options=["覚えていない", "CloudWatch", "Zabbix"]))
    assert out["ui"]["options"] == ["CloudWatch", "Zabbix", "覚えていない"]


def test_select_choices_are_kept_as_is(tools):
    """答えの種類が決まった質問（select）は、渡した選択肢のまま"""
    out = json.loads(tools["offer_choices"](question="立場は？", options=["主担当", "分担", "補助"], purpose="select"))
    assert out["ui"]["options"] == ["主担当", "分担", "補助"]
