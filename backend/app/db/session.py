"""
DB接続

環境変数 DATABASE_URL で接続先を切り替える。
  ローカル（未設定時）: sqlite:///./jobagent.db
  AWS               : postgresql+psycopg://USER:PASS@HOST:5432/jobagent_demo

AWS上では DB_SECRET_ID を設定すると、Secrets Manager から接続情報を取得する
（RDS が自動生成するシークレット形式 {"username","password","host","port","dbname"} に対応）。
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from urllib.parse import quote_plus

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker


def _url_from_secret(secret_id: str) -> str:
    import boto3  # AWS上でのみ必要

    sm = boto3.client("secretsmanager", region_name=os.getenv("AWS_REGION", "ap-northeast-1"))
    s = json.loads(sm.get_secret_value(SecretId=secret_id)["SecretString"])
    return (
        f"postgresql+psycopg://{quote_plus(s['username'])}:{quote_plus(s['password'])}"
        f"@{s['host']}:{s.get('port', 5432)}/{s.get('dbname', 'jobagent_demo')}"
    )


@lru_cache
def get_engine() -> Engine:
    if secret_id := os.getenv("DB_SECRET_ID"):
        url = _url_from_secret(secret_id)
    else:
        # `or` で既定値：.env に「DATABASE_URL=」と空で書かれていても SQLite を使う
        url = os.getenv("DATABASE_URL") or "sqlite:///./jobagent.db"

    if url.startswith("sqlite"):
        engine = create_engine(url, connect_args={"check_same_thread": False})

        # SQLite は外部キー制約がデフォルト無効なので有効化
        @event.listens_for(engine, "connect")
        def _fk_on(dbapi_conn, _):
            dbapi_conn.execute("PRAGMA foreign_keys = ON")

        return engine

    return create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)


SessionLocal = sessionmaker(bind=get_engine(), expire_on_commit=False)
