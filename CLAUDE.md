# CLAUDE.md — Job Agent

自律型マルチエージェントの転職活動アシスタント。転職活動中の本人が実際に使い、
同時に「AIエージェント開発」のポートフォリオとして GitHub で公開する。
経緯・決定事項・次のタスクは `docs/HANDOFF.md` を参照すること（作業開始時に必ず読む）。

## 開発者について（重要）
- オーナーはインフラ／AWS運用の経験者。Python・TypeScript の実装経験は浅く、**学びながら作っている**。
- 会話・説明・コミットメッセージ以外のコメントは **日本語**。
- コードを書いたら、何を・なぜ変えたかを短く日本語で説明する。初出の TypeScript / React の書き方には
  `【TypeScript基本①〜③】` 形式の解説コメントを付ける（`docs/LEARN_TYPESCRIPT.md` と対応）。
- 大きな変更の前に、方針を短く提示してから進める。

## 最重要の原則：経歴は「攻めるけど嘘にしない」
- 経歴ファクトDBが応募書類・面談資料の **唯一の情報源**。DB に無いことを書類に書かない。
- すべての事実に確からしさ（confidence）と情報源（source）を付ける。
  - `confirmed` 確定 / `recalled` 想起（AIの選択肢を見て思い出した）/ `estimated` 推定
  - `estimated` は **書類に使わない**（`usable_*` ビュー経由でしか書類作成側は読まない）
  - 自己学習は `learnings` テーブルで実務経験と分けて管理
- 「主導」「改善」などの表現は `tasks.ownership` / `tasks.initiative` を根拠にする。
- AI が思い出しを手伝うのはOK。思い出せない部分を推測で埋めて事実扱いするのはNG。

## 構成
```
frontend/   Next.js 15 (App Router) + TypeScript + Tailwind v4 + shadcn/ui 方式の部品
  src/lib/types.ts        API の型（backend/app/schemas.py と 1対1 で対応させる）
  src/lib/api.ts          サーバー側 fetch / src/lib/client-api.ts ブラウザ側（SSE）
  next.config.ts          /api/* を FastAPI に rewrite
backend/    FastAPI + SQLAlchemy 2 + Strands Agents
  app/services/factdb.py  経歴DBの読み書きは必ずここを通す（ルールを一か所に集約）
  app/agents/<name>/      エージェントごとに prompts.py / tools.py / runner.py
  app/db/models.py        スキーマ（SQLite と PostgreSQL 両対応）
docs/       HANDOFF.md（引き継ぎ）、LEARN_TYPESCRIPT.md（学習ガイド）
```

## コーディング規約
- API の JSON は camelCase、Python 側は snake_case（Pydantic `alias_generator=to_camel`）。
  型を変えたら `schemas.py` と `types.ts` を **必ず両方** 更新する。
- エージェントのツールは JSON 文字列 `{"result": ..., "ui": {...}}` を返す。
  `ui` は runner が SSE で画面に流す（`saved` / `choices` など）。
- LLM 接続は `LLM_PROVIDER` で切り替え（`demo` / `anthropic` / `bedrock`）。キーが無ければ demo。
  新しいエージェントにもデモモード（APIキー無しで画面確認できる台本）を用意する。
- 秘密情報（APIキー、DBパスワード）をコードに書かない。環境変数か Secrets Manager。
- UI はダークテーマ。色は `globals.css` の変数を使い、直接の色指定を増やさない。
  `npx shadcn init` は globals.css を上書きするので実行しない（`add` は可）。
- UI テーマは「シンプル」と「劇画」を切り替え可能にする方針。詳細は HANDOFF の「将来のタスク：劇画テーマ」
- キャラクター・セリフ・絵はすべてオリジナル。既存の漫画やアニメのキャラクター、顔つき、名前、決めゼリフに似せない（著作権のため）

## コマンド（Windows / PowerShell）
```powershell
# backend
cd backend; .\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --port 8000     # http://localhost:8000/docs
# frontend
cd frontend; npm run dev                       # http://localhost:3000
npm run build                                  # 型チェック込み。作業の最後に必ず通す
```

## 作業の進め方
- `main` に直接コミットしない。タスクごとに `feature/...` `fix/...` `chore/...` ブランチを切る。
- 作業の最後に `npm run build` と、バックエンドの起動確認（必要ならデモモードで会話を流す）を行う。
- コミットは小さく、メッセージは英語の命令形 + 必要なら日本語の補足。
- 終わったら `gh pr create` で PR を作り、変更点の要約を日本語で書く。マージはオーナーが判断する。
- 終わったタスクは `docs/HANDOFF.md` の「次のタスク」を更新する。

## 絶対にしないこと
- `*.db`、`.env`、本物の経歴データをコミットしない（デモ・公開用は架空の人物のデータのみ）。
- 求人サイトをスクレイピングしない（利用規約違反の恐れ）。収集はアラートメール・RSS・公式API・手動貼り付け。
- 応募やメール送信を自動で実行しない（必ず人が確認・承認）。
