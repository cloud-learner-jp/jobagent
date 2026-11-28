"""
データの移し替え（起動時に1回だけ実行する）

テーブルを足すだけなら create_all で済むが、「古い列のデータを新しいテーブルへ移す」ような変更は
ここに書く。実行済みかどうかは app_meta テーブルに印を残し、2回目以降は何もしない。
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.models import AppMeta, FieldLabel, Project

FIELD_LABELS_KEY = "migration.field_labels"


def backup_sqlite(engine: Engine, tag: str) -> Optional[Path]:
    """SQLite のファイルをコピーしてバックアップを作る（PostgreSQL では何もしない）。

    名前は jobagent.backup-<tag>-<日時>.db（拡張子 .db なので .gitignore の対象）
    """
    if engine.url.get_backend_name() != "sqlite" or not engine.url.database:
        return None
    src = Path(engine.url.database)
    if not src.exists():
        return None
    dst = src.with_name(f"{src.stem}.backup-{tag}-{datetime.now():%Y%m%d-%H%M%S}{src.suffix}")
    shutil.copy2(src, dst)
    return dst


def migrate_field_labels(engine: Engine) -> int:
    """プロジェクトの「期間の確からしさ」「人数が概数」の列を、field_labels（項目ごとのラベル）へ移す。

    - 全体のラベルと同じ期間のラベルは移さない（field_labels は「全体と違う項目」だけを持つ）
    - 人数が概数なら、team_size に approximate=True を付ける（ラベルは全体と同じ）
    - 移した件数を返す。実行済みなら 0
    """
    with Session(engine) as db:
        if db.get(AppMeta, FIELD_LABELS_KEY):
            return 0
        projects = list(db.scalars(select(Project)))
        todo = []
        for p in projects:
            if p.start_ym and p.period_confidence and p.period_confidence != p.confidence:
                todo.append(FieldLabel(entity_type="project", entity_id=p.id, field="period",
                                       confidence=p.period_confidence, source=p.source))
            if p.team_size and p.team_size_is_estimate:
                todo.append(FieldLabel(entity_type="project", entity_id=p.id, field="team_size",
                                       confidence=p.confidence, source=p.source, approximate=True))
        if todo:
            backup_sqlite(engine, "field-labels")  # 念のため、移す前の DB を残す
            db.add_all(todo)
        db.add(AppMeta(key=FIELD_LABELS_KEY, value=f"done {datetime.now().isoformat(timespec='seconds')} ({len(todo)})"))
        db.commit()
        return len(todo)


# あとから足した列（既存の DB の表には create_all では足されないので、無ければ足す）
#   値の無い列（NULL 可）だけを書くこと。ALTER TABLE ADD COLUMN は既存の行を NULL にする
ADDED_COLUMNS = {
    "documents": ("company_url", "company_profile_id"),
    "learnings": ("period",),
}

LEARNING_LINKS_KEY = "migrate_learning_repo_url"


def migrate_learning_links(engine: Engine) -> int:
    """1回だけ：learnings.repo_url（URL 1つ）を learning_links へ移す。移した件数を返す"""
    from app.db.models import Learning, LearningLink

    with Session(engine) as db:
        if db.get(AppMeta, LEARNING_LINKS_KEY):
            return 0
        todo = [lr for lr in db.scalars(select(Learning)) if lr.repo_url and not lr.links]
        for lr in todo:
            db.add(LearningLink(learning_id=lr.id, url=lr.repo_url.strip()))
        db.add(AppMeta(key=LEARNING_LINKS_KEY, value=f"done {datetime.now().isoformat(timespec='seconds')} ({len(todo)})"))
        db.commit()
        return len(todo)


def add_missing_columns(engine: Engine) -> list[str]:
    """ADDED_COLUMNS のうち、DB の表に無い列を足す。足した列名を返す"""
    from sqlalchemy import inspect, text

    from app.db.models import Base

    insp = inspect(engine)
    added = []
    with engine.begin() as conn:
        for table, columns in ADDED_COLUMNS.items():
            if not insp.has_table(table):
                continue
            existing = {c["name"] for c in insp.get_columns(table)}
            for name in columns:
                if name in existing:
                    continue
                col = Base.metadata.tables[table].c[name]
                conn.execute(text(f'ALTER TABLE {table} ADD COLUMN {name} {col.type.compile(engine.dialect)}'))
                added.append(f"{table}.{name}")
    return added
