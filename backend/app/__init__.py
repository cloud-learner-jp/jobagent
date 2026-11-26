"""
Job Agent バックエンド

パッケージを読み込んだ最初の時点で backend/.env を環境変数に取り込む。
ここに置くと、uvicorn でも `python -m app.db.init_db` でも同じように効く。
"""
from pathlib import Path

from dotenv import load_dotenv

# backend/.env（このファイルの1つ上のフォルダ）。起動した場所（カレントディレクトリ）に関係なく見つかるよう絶対パスで指定
# override=False：OS やコンテナ（ECS）で既に設定された環境変数を優先し、.env では上書きしない
load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)
