-- ============================================================
-- 既存 RDS for PostgreSQL に、デモ用DBと専用ユーザーを追加する
-- 管理ユーザー（マスターユーザー）で psql 接続して実行
-- ※ パスワードはここに書かず、実行時に置き換えるか
--   Secrets Manager で生成したものを使う
-- ============================================================

-- 1. アプリ専用ユーザー（ログイン可・その他権限なし）
CREATE ROLE jobagent_app WITH LOGIN PASSWORD :'app_password';
-- RDSの管理ユーザーは本物のsuperuserではないため、
-- 下の AUTHORIZATION 指定に必要なメンバーシップを付与しておく
GRANT jobagent_app TO CURRENT_USER;

-- 2. デモ用データベース（所有者は管理ユーザーのまま）
CREATE DATABASE jobagent_demo;
REVOKE ALL ON DATABASE jobagent_demo FROM PUBLIC;
GRANT CONNECT ON DATABASE jobagent_demo TO jobagent_app;

-- （任意）既存アプリのDBへの接続も明示的に禁止する場合:
--   REVOKE CONNECT ON DATABASE <既存DB名> FROM jobagent_app;
-- ※ 既存DBで「REVOKE ... FROM PUBLIC」をすると既存アプリが
--   接続できなくなる可能性があるので、PUBLIC には触らないこと

-- 3. jobagent_demo に接続し直して、スキーマ権限を設定
\c jobagent_demo

REVOKE ALL ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA IF NOT EXISTS app AUTHORIZATION jobagent_app;
ALTER ROLE jobagent_app IN DATABASE jobagent_demo SET search_path = app;

-- これで jobagent_app は app スキーマ内でのみテーブル作成・読み書きができる
-- （既存アプリのDBには一切アクセスできない）

-- 実行例:
--   psql "host=<RDSエンドポイント> dbname=postgres user=<管理ユーザー> sslmode=require" \
--        -v app_password='<Secrets Managerで生成した値>' -f rds_setup.sql
