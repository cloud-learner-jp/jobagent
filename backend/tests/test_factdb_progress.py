"""factdb.profile_name / interview_progress のテスト（ダッシュボードの入口カード用）"""
from __future__ import annotations

from app.db.models import Profile
from app.services import factdb


def test_profile_name_empty_is_none(db):
    assert factdb.profile_name(db) is None
    db.add(Profile(name="   "))
    db.commit()
    assert factdb.profile_name(db) is None


def test_profile_name_is_trimmed(db):
    db.add(Profile(name=" Taro Yamada "))
    db.commit()
    assert factdb.profile_name(db) == "Taro Yamada"


def test_progress_without_projects(db):
    pr = factdb.interview_progress(db)
    assert pr["completeness"] == 0
    assert pr["project_id"] is None
    assert "直近のお仕事" in pr["next_question"]


def test_progress_asks_first_missing_item_in_interview_order(db):
    p = factdb.upsert_project(db, title="架空の運用案件", start_ym="2021-04", employment_type="SES")
    pr = factdb.interview_progress(db)
    # 期間・雇用形態は埋まっている → 次は立場・役割
    assert pr["next_topic"] == "立場・役割"
    assert "架空の運用案件" in pr["next_question"]
    assert pr["project_id"] == p.id
    assert (pr["filled_items"], pr["total_items"]) == (2, 7)
    assert pr["completeness"] == 29


def test_progress_counts_tasks_tools_achievements(db):
    p = factdb.upsert_project(
        db, title="架空の案件", start_ym="2021-04", employment_type="SES", role="運用", team_size=5,
    )
    factdb.add_task(db, project_id=p.id, description="監視")
    factdb.add_tool_usage(db, project_id=p.id, tool_name="CloudWatch")
    pr = factdb.interview_progress(db)
    assert pr["next_topic"] == "成果"
    factdb.add_achievement(db, project_id=p.id, description="手順書を整備")
    pr = factdb.interview_progress(db)
    assert pr["completeness"] == 100
    assert pr["next_topic"] == "エピソード"
