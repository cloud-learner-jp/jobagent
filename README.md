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

### 必要なもの
- Python 3.12 以上（3.14 で動作確認済み）
- Node.js 20 以上（v26 で動作確認済み）。`node --version` が通らない場合は https://nodejs.org からインストールし、
  **ターミナルを開き直す**（PATH は新しく開いたターミナルにしか反映されません）

ターミナルを2つ開きます。

**1. バックエンド（Windows / PowerShell）**
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m app.db.init_db           # 経歴DB（jobagent.db）を作成
uvicorn app.main:app --reload --port 8000
```
→ http://localhost:8000/docs で API ドキュメントが見られます。
`http://localhost:8000/api/health` が `{"status":"ok"}` を返せば起動成功です。

> **`Activate.ps1` で「このシステムではスクリプトの実行が無効になっている」と出たら**
> PowerShell の実行ポリシーが原因です。次のどちらかで対処します。
> ```powershell
> # そのターミナルだけ一時的に許可（おすすめ）
> Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
> # 自分のユーザーで恒久的に許可
> Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
> ```
> 有効化せずに `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000` と直接実行しても動きます。

> **Windows で `--reload` がコードの変更を拾わないことがある**
> エディタや `git checkout` / `git pull` で書き換えたファイルを、変更検知（WatchFiles）が見落とし、
> **古いコードのまま動き続ける** ことがあります（ログに `Reloading...` が出ないのが目印）。
> 次のようにポーリング方式で起動すると確実です。迷ったら、pull の後はバックエンドを再起動してください。
> ```powershell
> $env:WATCHFILES_FORCE_POLLING = "true"
> uvicorn app.main:app --reload --port 8000
> ```

<details>
<summary>macOS / Linux の場合</summary>

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.db.init_db
uvicorn app.main:app --reload --port 8000
```
</details>

**テスト（バックエンド）**
```powershell
cd backend
pip install -r requirements-dev.txt   # pytest が入る
python -m pytest                       # メモリ上の空DBで動く。jobagent.db には触らない
```

**2. フロントエンド**
```powershell
cd frontend
npm install
npm run dev
```
→ http://localhost:3000

バックエンドが止まっていても、フロントはデモデータで表示されます（黄色い帯が出ます）。
ユーザー名の後ろに `(API)` が付いていれば、バックエンドとつながっています。

### AIモデルの設定（インタビュー担当）
何も設定しなければ **デモモード**（台本で動く。APIキー不要）で起動します。
本物のエージェントを動かすには、`backend/.env` に設定を書いてから **バックエンドを起動（または再起動）** します。
`.env` は Git に入りません。起動時に自動で読み込まれます（OS の環境変数が設定済みならそちらが優先）。

```powershell
cd backend
Copy-Item .env.example .env
notepad .env
```

```ini
# Claude API を使う場合
ANTHROPIC_API_KEY=（console.anthropic.com で発行したキー）
# 任意：モデルを変える（空なら claude-sonnet-5-5）
ANTHROPIC_MODEL_ID=

# Bedrock を使う場合（AWS の認証情報が必要）
LLM_PROVIDER=bedrock
AWS_REGION=ap-northeast-1
BEDROCK_MODEL_ID=（Bedrockコンソールのモデルカタログで確認したID）
```
`http://localhost:8000/api/interview/status` が `{"provider":"anthropic"}`（または `bedrock`）を返せば切り替わっています。
画面右上のバッジも「デモモード」から「Claude API」「Bedrock」に変わります。

> `uvicorn --reload` は `.py` の変更しか検知しないので、`.env` を書き換えたらバックエンドを再起動してください。

### 接続先の変更
`frontend/.env.local` に書きます。
```
API_BASE_URL=http://localhost:8000
```

## shadcn/ui について
`components/ui/` の部品は shadcn/ui と同じ書き方で手作りしています。
ほかの部品（Dialog、Tabs、Table など）が欲しくなったら、ローカルで次を実行して追加できます。
```powershell
cd frontend
npx shadcn@latest add dialog tabs table
```
`npx shadcn init` は `globals.css`（ダークテーマの色）を上書きするので **実行しないでください**。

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
