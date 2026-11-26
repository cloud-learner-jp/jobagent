# Job Agent

自律型マルチエージェントの転職活動アシスタント。
求人の収集・評価から、事実に基づく応募書類の作成、面談準備までを複数のAIエージェントが分担し、
フィードバックから学び続けます。

> 現在：**フェーズ1** — ⑨経歴インタビュー担当とチャット画面

## 構成

```
jobagent-app/
├─ frontend/          Next.js 15 + TypeScript + Tailwind CSS v4（shadcn/ui 方式の部品）
│  └─ src/
│     ├─ app/page.tsx              ダッシュボード画面
│     ├─ components/ui/            Card / Button / Badge
│     ├─ components/dashboard/     画面の部品
│     └─ lib/                      types.ts（型）・api.ts（fetch）・mock.ts
├─ backend/           FastAPI + Pydantic + SQLAlchemy
│  ├─ app/main.py                  API
│  ├─ app/api/interview.py         インタビューAPI（SSEストリーミング）
│  ├─ app/agents/interviewer/      ⑨経歴インタビュー担当（Strands Agents）
│  ├─ app/services/factdb.py       経歴DBの読み書き（ルールを一か所に集約）
│  ├─ app/schemas.py               レスポンスの型（types.ts と対応）
│  ├─ app/db/                      経歴ファクトDB（SQLite / PostgreSQL）
│  └─ rds_setup.sql                既存RDSにデモ用DBを追加するSQL
└─ docs/LEARN_TYPESCRIPT.md        TypeScript 最低限ガイド＋練習問題
```

## ローカルで動かす

ターミナルを2つ開きます。

**1. バックエンド**
```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.db.init_db           # 経歴DB（jobagent.db）を作成
uvicorn app.main:app --reload --port 8000
```
→ http://localhost:8000/docs で API ドキュメントが見られます

**2. フロントエンド**
```bash
cd frontend
npm install
npm run dev
```
→ http://localhost:3000

バックエンドが止まっていても、フロントはデモデータで表示されます（黄色い帯が出ます）。
ユーザー名の後ろに `(API)` が付いていれば、バックエンドとつながっています。

### AIモデルの設定（インタビュー担当）
何も設定しなければ **デモモード**（台本で動く。APIキー不要）で起動します。
本物のエージェントを動かすには、`backend/.env` などで環境変数を設定してから起動します。

```bash
# Claude API を使う場合
export ANTHROPIC_API_KEY=sk-ant-...
# 任意：モデルを変える
export ANTHROPIC_MODEL_ID=claude-sonnet-5-5

# Bedrock を使う場合（AWS の認証情報が必要）
export LLM_PROVIDER=bedrock
export AWS_REGION=ap-northeast-1
export BEDROCK_MODEL_ID=<Bedrockコンソールのモデルカタログで確認したID>
```
画面右上のバッジが「デモモード」から「Claude API」「Bedrock」に変われば切り替わっています。

### 接続先の変更
`frontend/.env.local` に書きます。
```
API_BASE_URL=http://localhost:8000
```

## shadcn/ui について
`components/ui/` の部品は shadcn/ui と同じ書き方で手作りしています。
ほかの部品（Dialog、Tabs、Table など）が欲しくなったら、ローカルで次を実行して追加できます。
```bash
cd frontend
npx shadcn@latest init     # 初回のみ。既存の globals.css は上書きされるので注意
npx shadcn@latest add dialog tabs table
```

## ロードマップ
| フェーズ | 内容 |
|---|---|
| 0 ✅ | 土台：ダッシュボード画面、API 接続、経歴DB スキーマ |
| 1 ✅ | ⑨経歴インタビュー担当＋チャット画面（SSE、選択肢、確からしさラベル、ライブ更新） |
| 2 | ③マッチング担当＋求人画面 |
| 3 | ④書類作成・⑤事実確認・⑤'採用担当役の掛け合い＋リアルタイム表示（SSE） |
| 4 | ①収集・②解析、定期実行、⑦改善担当＋精度グラフ |
| 5 | ⑥面接コーチ・⑧面談準備、ログイン、AWS（ECS＋RDS）デプロイ |

## 注意
- `jobagent.db` には本物の経歴が入るので、Git にコミットしないこと（`.gitignore` 済み）
- AWS のデモ環境には**架空の人物のデータ**だけを置く
