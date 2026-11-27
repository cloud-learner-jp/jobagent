"""factdb.upsert_project のテスト。

特に「記録済みのプロジェクトに一部の項目を足すために呼び直すと、
プロジェクト全体の確からしさが下がる」問題（2026-11-27 に本物の Claude で発生）を防げているかを確かめる。
"""
from __future__ import annotations

import pytest

from app.services import factdb
from app.services.factdb import FactDbError


def _labels(db, p) -> dict:
    """そのプロジェクトの項目ごとのラベル {field: (confidence, approximate)}"""
    rows = factdb.get_field_labels(db, "project", [p.id]).get(p.id, {})
    return {f: (fl.confidence, fl.approximate) for f, fl in rows.items()}


def _period(db, p) -> str:
    return factdb.effective_confidence(factdb.get_field_labels(db, "project", [p.id]).get(p.id, {}), "period", p.confidence)


def _imported_project(db):
    """職務経歴書から取り込んだ直後のプロジェクト（確定・文書由来）"""
    return factdb.upsert_project(
        db, title="架空の運用プロジェクト", start_ym="2020-04", end_ym="2022-03",
        summary="架空の会社でのサーバー運用", confidence="confirmed", source="document",
    )


# ---------- 新規作成 ----------
def test_create_uses_defaults(db):
    p = factdb.upsert_project(db, title="架空プロジェクト")
    assert p.id == "P001"
    assert p.confidence == "confirmed"
    assert p.source == "memory"


def test_create_requires_title(db):
    with pytest.raises(FactDbError):
        factdb.upsert_project(db, summary="タイトルなし")


def test_create_estimated_project_period_is_not_confirmed(db):
    # 推定のプロジェクトの期間だけが「確定」になってしまわないこと
    p = factdb.upsert_project(db, title="うろ覚えの案件", start_ym="2015-04", confidence="estimated")
    assert _period(db, p) == "estimated"
    assert _labels(db, p) == {}            # 全体と同じなので、項目ごとの行は作らない


def test_invalid_confidence_is_rejected(db):
    with pytest.raises(FactDbError):
        factdb.upsert_project(db, title="x", confidence="maybe")


# ---------- 更新：ラベルを下げない ----------
def test_update_with_recalled_team_size_keeps_project_confidence(db):
    """今回の不具合の再現：人数（想起）を足すために呼び直しても、全体は確定のまま"""
    p = _imported_project(db)
    p = factdb.upsert_project(
        db, project_id=p.id, team_size=30, confidence="recalled", source="ai_suggested",
    )
    assert p.confidence == "confirmed"
    assert p.source == "document"          # 最初の情報源も変わらない
    assert p.team_size == 30               # 人数は team_size 列に入る
    assert p.summary == "架空の会社でのサーバー運用"   # 概要は書き換わらない


def test_update_with_estimated_team_size_labels_only_team_size(db):
    p = _imported_project(db)
    p = factdb.upsert_project(db, project_id=p.id, team_size=30, confidence="estimated")
    assert p.confidence == "confirmed"
    assert _labels(db, p) == {"team_size": ("estimated", False)}


def test_approximate_team_size(db):
    """「30人くらい」：ラベルは全体と同じ（確定）だが概数"""
    p = _imported_project(db)
    p = factdb.upsert_project(db, project_id=p.id, team_size=30, team_size_is_estimate=True)
    assert _labels(db, p) == {"team_size": ("confirmed", True)}


def test_lower_confidence_labels_every_given_field(db):
    """低いラベルで複数の項目を渡したら、渡した項目すべてに付く（期間・人数以外も）"""
    p = _imported_project(db)
    p = factdb.upsert_project(db, project_id=p.id, role="運用リーダー", employment_type="SES", confidence="recalled")
    assert _labels(db, p) == {"role": ("recalled", False), "employment_type": ("recalled", False)}


def test_update_period_with_lower_confidence_goes_to_period_confidence(db):
    p = _imported_project(db)
    p = factdb.upsert_project(db, project_id=p.id, start_ym="2020-05", confidence="recalled")
    assert p.confidence == "confirmed"
    assert _period(db, p) == "recalled"
    assert p.start_ym == "2020-05"


def test_explicit_period_confidence_wins(db):
    p = _imported_project(db)
    p = factdb.upsert_project(
        db, project_id=p.id, end_ym="2022-06", period_confidence="estimated", confidence="recalled",
    )
    assert _period(db, p) == "estimated"
    assert p.confidence == "confirmed"


def test_update_without_confidence_changes_only_given_fields(db):
    p = _imported_project(db)
    p = factdb.upsert_project(db, project_id=p.id, role="運用担当")
    assert p.role == "運用担当"
    assert p.title == "架空の運用プロジェクト"
    assert (p.confidence, p.source, _period(db, p)) == ("confirmed", "document", "confirmed")


# ---------- 更新：上げるのは可、強制的に下げるのは force ----------
def test_update_can_raise_confidence(db):
    p = factdb.upsert_project(db, title="うろ覚えの案件", confidence="estimated")
    p = factdb.upsert_project(db, project_id=p.id, confidence="confirmed")
    assert p.confidence == "confirmed"


def test_force_allows_downgrade_and_source_change(db):
    p = _imported_project(db)
    p = factdb.upsert_project(
        db, project_id=p.id, confidence="estimated", source="memory", force=True,
    )
    assert p.confidence == "estimated"
    assert p.source == "memory"


def test_update_unknown_project_is_rejected(db):
    with pytest.raises(FactDbError):
        factdb.upsert_project(db, project_id="P999", team_size=3)
