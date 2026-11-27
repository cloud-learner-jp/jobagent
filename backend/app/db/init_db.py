"""
テーブルとビューを作成する

  python -m app.db.init_db
"""
from sqlalchemy import text

from app.db.migrations import add_missing_columns, migrate_field_labels, migrate_learning_links
from app.db.models import Base
from app.db.session import get_engine

# 書類に使ってよい情報だけ（🟡 estimated を除外）
VIEWS = {
    "usable_tasks": """
        SELECT * FROM tasks WHERE confidence IN ('confirmed','recalled')
    """,
    "usable_project_tools": """
        SELECT * FROM project_tools WHERE confidence IN ('confirmed','recalled')
    """,
    "usable_achievements": """
        SELECT * FROM achievements WHERE confidence IN ('confirmed','recalled')
    """,
    # 面談で「曖昧」と伝えるべき項目
    "vague_items": """
        SELECT 'task' AS kind, project_id, description AS item
          FROM tasks WHERE confidence = 'estimated'
        UNION ALL
        SELECT 'tool' AS kind, pt.project_id, t.name AS item
          FROM project_tools pt JOIN tools t ON t.id = pt.tool_id
         WHERE pt.confidence = 'estimated'
    """,
}


def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(engine)
    for col in add_missing_columns(engine):  # あとから足した列を、既存の表に足す
        print(f"added column: {col}")
    with engine.begin() as conn:
        for name, sql in VIEWS.items():
            conn.execute(text(f"DROP VIEW IF EXISTS {name}"))
            conn.execute(text(f"CREATE VIEW {name} AS {sql}"))
    moved = migrate_field_labels(engine)  # 1回だけ。古い列（期間・人数のラベル）を field_labels へ
    if moved:
        print(f"migrated field labels: {moved}")
    links = migrate_learning_links(engine)  # 1回だけ。learnings.repo_url を learning_links へ
    if links:
        print(f"migrated learning links: {links}")
    print(f"initialized: {engine.url.render_as_string(hide_password=True)}")


if __name__ == "__main__":
    init_db()
