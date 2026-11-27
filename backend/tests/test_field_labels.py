"""項目ごとのラベル（field_labels）と、ラベル変更の記録（label_changes）のテスト

- ラベルが変わったら、きっかけ（資料・本人の言葉・選択肢）と一緒に記録されるか
- インタビュー中なら、直前の本人の回答に紐づくか
- 一度付けた項目のラベルは下がらないか（手動修正の force だけは下げられる）
- 古い列（期間・人数）からの移し替えが1回だけ動き、移す前にバックアップを作るか
"""
from __future__ import annotations

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.migrations import migrate_field_labels
from app.db.models import Base, FieldLabel, LabelChange, Project
from app.services import factdb


def _changes(db) -> list[LabelChange]:
    return list(db.scalars(select(LabelChange).order_by(LabelChange.id)))


def test_raising_project_confidence_is_logged_with_answer(db):
    p = factdb.upsert_project(db, title="うろ覚えの案件", confidence="estimated")
    # インタビュー：質問 → 本人の回答（資料で確認した）
    factdb.log_question(db, session_id="s-test-01", question="期間は資料で確認できますか？")
    log_id = factdb.record_answer(db, session_id="s-test-01", answer="スキルシートにありました")
    factdb.upsert_project(db, project_id=p.id, confidence="confirmed", source="document", session_id="s-test-01")

    [c] = _changes(db)
    assert (c.entity_type, c.entity_id, c.field) == ("project", p.id, None)
    assert (c.old_confidence, c.new_confidence, c.trigger) == ("estimated", "confirmed", "document")
    assert c.interview_log_id == log_id       # きっかけになった回答に紐づく


def test_field_label_is_logged_and_not_lowered(db):
    p = factdb.upsert_project(db, title="架空の案件", start_ym="2020-04", confidence="confirmed")
    factdb.upsert_project(db, project_id=p.id, start_ym="2020-05", confidence="recalled", source="ai_suggested")
    factdb.upsert_project(db, project_id=p.id, start_ym="2020-06", confidence="estimated")   # 下げようとしても

    labels = factdb.get_field_labels(db, "project", [p.id])[p.id]
    assert labels["period"].confidence == "recalled"          # 下がらない
    changes = [(c.field, c.old_confidence, c.new_confidence, c.trigger) for c in _changes(db)]
    assert changes == [("period", "confirmed", "recalled", "choice")]


def test_field_label_row_is_removed_when_equal_to_overall(db):
    p = factdb.upsert_project(db, title="架空の案件", start_ym="2020-04", confidence="confirmed")
    factdb.upsert_project(db, project_id=p.id, start_ym="2020-05", confidence="recalled")
    # 資料で確認して、期間も確定に戻った → 全体と同じなので行は消える（変更は記録される）
    factdb.upsert_project(db, project_id=p.id, start_ym="2020-05", period_confidence="confirmed", source="document")
    assert factdb.get_field_labels(db, "project", [p.id]) == {}
    assert [(c.old_confidence, c.new_confidence) for c in _changes(db)][-1] == ("recalled", "confirmed")


def test_force_can_lower_field_label(db):
    p = factdb.upsert_project(db, title="架空の案件", start_ym="2020-04")
    factdb.upsert_project(db, project_id=p.id, start_ym="2020-05", confidence="recalled")
    factdb.upsert_project(db, project_id=p.id, start_ym="2020-05", period_confidence="estimated", force=True)
    assert factdb.get_field_labels(db, "project", [p.id])[p.id]["period"].confidence == "estimated"
    assert _changes(db)[-1].trigger == "manual"


def test_task_and_tool_label_changes_are_logged(db):
    p = factdb.upsert_project(db, title="架空の案件")
    t = factdb.add_task(db, project_id=p.id, description="障害の一次対応", confidence="estimated")
    factdb.update_task(db, task_id=t.id, confidence="confirmed", source="document")
    factdb.add_tool_usage(db, project_id=p.id, tool_name="CloudWatch", confidence="recalled", source="ai_suggested")
    factdb.add_tool_usage(db, project_id=p.id, tool_name="CloudWatch", confidence="confirmed", source="memory")
    got = [(c.entity_type, c.old_confidence, c.new_confidence, c.trigger) for c in _changes(db)]
    assert got == [("task", "estimated", "confirmed", "document"),
                   ("project_tool", "recalled", "confirmed", "user_statement")]


def test_project_dict_shows_field_labels(db):
    p = factdb.upsert_project(db, title="架空の案件", start_ym="2020-04")
    factdb.upsert_project(db, project_id=p.id, start_ym="2020-05", team_size=30, team_size_is_estimate=True,
                          confidence="recalled")
    d = factdb.project_to_dict(p)
    assert d["periodConfidence"] == "recalled"
    assert d["fieldLabels"]["teamSize"] == {"confidence": "recalled", "approximate": True}


def test_migration_moves_old_columns_once_with_backup(tmp_path):
    db_file = tmp_path / "jobagent.db"
    engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        # 古い列にだけ値が入っている、移行前の DB（架空のデータ）
        s.add_all([
            Project(id="P001", title="架空A", start_ym="2019-04", period_confidence="estimated",
                    confidence="confirmed", source="document", team_size=20, team_size_is_estimate=True),
            Project(id="P002", title="架空B", start_ym="2021-04", period_confidence="confirmed", confidence="confirmed"),
        ])
        s.commit()

    assert migrate_field_labels(engine) == 2
    assert migrate_field_labels(engine) == 0              # 2回目は何もしない
    with Session(engine) as s:
        rows = {(r.entity_id, r.field): (r.confidence, r.approximate) for r in s.scalars(select(FieldLabel))}
    assert rows == {("P001", "period"): ("estimated", False), ("P001", "team_size"): ("confirmed", True)}
    assert len(list(tmp_path.glob("jobagent.backup-field-labels-*.db"))) == 1
    engine.dispose()
