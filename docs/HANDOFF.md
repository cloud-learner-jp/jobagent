# 引き継ぎメモ（HANDOFF）

claude.ai のチャットで設計・実装してきた内容を、Claude Code に引き継ぐためのメモ。
**Claude Code はこのファイルの「次のタスク」を上から順に進める。** 終わったら更新すること。

最終更新：2026-11-27（タスク3.5-1「save_project でラベルが下がる問題」を修正。DB整理はオーナーの判断待ち）

---

## 1. プロジェクトの目的
- 転職活動中のオーナーが **実際に毎日使う** 自律型マルチエージェントアプリ。
- 同時に、AIエージェント開発（アプリ側）のポートフォリオ。AWS 運用のポートフォリオ
  （別リポジトリ `aws-ops-practice`）とは分けて管理する。
- 「常にブラッシュアップし続ける」：フィードバックと応募結果から学び、精度が上がることを数字で見せる。

## 2. 決定事項（理由つき）
| 項目 | 決定 | 理由 |
|---|---|---|
| 画面 | Next.js + shadcn/ui 方式（ダークテーマ） | 見た目と「アプリ開発ができる」アピールを最優先 |
| API | FastAPI | エージェント・DB を Python のまま書ける。画面と分離して差し替え可能に |
| エージェント | Strands Agents | AWS 公式OSS。Bedrock / AgentCore への移行がしやすい |
| LLM | 開発は Claude API、本番は Bedrock を想定 | Bedrock は IAM 認証で APIキー管理が不要 |
| DB | ローカル SQLite → AWS では既存 RDS（PostgreSQL）内に `jobagent_demo` DB を追加 | RDS を増やさずコストを抑える。`backend/rds_setup.sql` 参照 |
| AWS | 既存の aws-ops-practice のコンテナ環境（ECS）にサービスを追加 | 完成後に移す。開発中はローカル |
| データ | AWS のデモ環境には **架空の人物のデータのみ**。本物の経歴はローカルに置く | 個人情報保護 |
| 求人収集 | スクレイピングしない。アラートメール（Gmail API）・RSS・手動貼り付け | 求人サイトの利用規約 |

## 3. エージェント構成（全体設計）
| # | 名前 | 役割 | 状態 |
|---|---|---|---|
| ① | 収集 | アラートメール等から新着求人を集める | 未着手 |
| ② | 解析 | 求人文を構造化（年収・必須スキル・勤務地など） | 未着手 |
| ③ | マッチング | 経歴DBと好みから 0〜100点＋理由 | **次（フェーズ2）** |
| ④ | 書類作成 | ファクトだけを使って「攻めた」職務経歴・志望動機 | 未着手 |
| ⑤ | 事実確認 | 一文ずつ根拠（fact_refs）を照合し、盛りすぎを差し戻す | 未着手 |
| ⑤' | 採用担当役 | 面接官目線で「弱い・刺さらない」を差し戻す | 未着手 |
| ⑥ | 面接コーチ | 想定質問・企業研究 | 未着手 |
| ⑦ | 改善担当 | 👍👎・応募結果から学習。プロンプト改善は Evals 合格時のみ採用 | 未着手 |
| ⑧ | 面談準備 | 面談で話す用の肉付け経歴書（STAR・深掘り想定・曖昧箇所の伝え方） | 未着手 |
| ⑨ | 経歴インタビュー | 質問して経歴DBを育てる。曖昧なら選択肢で思い出しを手伝う | **完成（フェーズ1）** |
| ⑩ | 学習プランナー | 🟡推定や求人とのギャップから、ハンズオン計画を作る | 未着手 |

④⑤⑤' は「作る役」と「盛りすぎを止める役」と「弱すぎを指摘する役」の掛け合い（上限3回）。

## 4. 現在の状態
### できていること
- フェーズ0：ダッシュボード画面（`/`）、FastAPI 接続、経歴DB スキーマ
- フェーズ1：⑨経歴インタビュー担当＋チャット画面（`/interview`）
  - SSE ストリーミング、選択肢チップ（複数選択可）、保存した事実の表示、右パネルのライブ更新
  - 確からしさラベル判定、インタビュー履歴（AI提案・本人回答・結果ラベル）を `interview_log` に保存
  - ダッシュボードの経歴DB集計は実DBから取得（その他の数字はまだデモデータ）
- 2026-11-27 に追加・確認したこと（PR #1〜#4 マージ済み）
  - Windows 11 / Python 3.14 / Node v26 でローカル起動を確認。README を PowerShell 手順に
  - `backend/.env` を起動時に読む。**本物の Claude（claude-sonnet-5-5）で会話できる**
  - 出力上限 16000、上限で切れたら自動で続きを生成（最大2回）、ツールは順番に実行
  - **オーナーの本物の職務経歴書を `/interview` に貼り付けて、ローカルの `jobagent.db` に取り込み済み**
    （プロジェクトの基本情報まで。作業・ツール・成果の詳細はこれから1件ずつ詰める）

### 注意点・既知の課題
- **Windows では `uvicorn --reload` が変更を見落とし、古いコードのまま動くことがある**（今日実際に起きた）。
  `WATCHFILES_FORCE_POLLING=true` を付けて起動するか、pull・ブランチ切り替えの後は再起動する（README 参照）
- ~~`jobagent.db` の整理待ちデータ~~ → 2026-11-27 にオーナーの判断で整理済み（本物の経歴なので内容はここに書かない）
  - 事前にバックアップ `backend/jobagent.backup-2026-11-27.db` を作成（`*.db` なので Git 対象外）
  - 作業 id=4・8・9 を削除。id=11 と 12 を統合（12 の initiative を 11 に移して 12 を削除）
  - P001 の source を document に修正（`upsert_project(force=True)`）
  - `interview_log` id=1（結果ラベルが空・エスケープ形式）は、オーナーの判断でそのまま残す
- **インタビュー担当のプロンプト・ツールの課題**（本物の Claude で確認して判明）
  - ~~`save_project` の呼び直しでプロジェクト全体の `confidence` が下がる~~ → 修正済み（PR: fix/interviewer-prompt）。
    人数が概要文に入る点はプロンプトで指示済み。本物の Claude での再確認はまだ
  - 雇用形態など、選択肢を `offer_choices` ではなく本文に書いて聞くことがある
  - 1ターンに関連する質問を2つ聞くことがある（「全体で何人？インフラ担当は何人？」）
- **確からしさの記録の課題**（オーナーの要望、2026-11-27）
  - 確からしさが **上がった** とき（例：推定 → 確定）、何をきっかけに上がったか（資料で確認した、本人が思い出した等）が残らない。
    → `interview_log` に残す（どの事実が、どのラベルからどのラベルへ、何をきっかけに）
  - 項目ごとの確からしさを持てる欄が、期間（`period_confidence`）と人数の概数（`team_size_is_estimate`）しかない。
    「人数＝想起」などは今は保存できず捨てられる。
    → 人数・期間・役割など、項目ごとの確からしさを汎用的に持てる仕組みを検討する
- エージェントの会話履歴はメモリ上（サーバー再起動で消える）。DB の事実は残る。
- `npm audit` で Next.js 同梱の postcss に脆弱性（high 1・moderate 1）。解消には Next 16 へのメジャー更新が必要
- `components/ui/` は shadcn/ui を手作りで再現したもの（作成環境から shadcn のレジストリに接続できなかったため）。
- テストは `backend/tests/`（pytest）。今は `upsert_project` と `save_project` ツールのみ。

---

## 5. 次のタスク（上から順に）

### ▶ 明日最初にやること（2026-11-28〜）
1. ~~バックエンドを `WATCHFILES_FORCE_POLLING=true` 付きで起動し、`anthropic` を確認~~ ✅（ポーリングで自動リロードも確認）
2. ~~`jobagent.db` の整理~~ ✅（バックアップを取ってから実行。詳細は「4. 注意点・既知の課題」）
3. ~~`save_project` の呼び直しで確からしさが下がる問題を `factdb.py` で防ぐ~~ ✅（PR: fix/interviewer-prompt）
4. 本物の Claude で、取り込んだプロジェクトに人数・期間を足す会話をして、ラベルが下がらないことを確認


### ~~タスク1：改行コードを LF にそろえる（chore）~~ ✅ 完了（PR: chore/line-endings）
`.gitattributes`（`* text=auto eol=lf`）を追加。既存ファイルはもともと LF だったため renormalize の差分は無し。

ブランチ：`chore/line-endings`
1. リポジトリ直下に `.gitattributes` を作成：
   ```
   * text=auto eol=lf
   *.png binary
   *.ico binary
   ```
2. `git add --renormalize .` で既存ファイルを正規化し、コミット
3. `git add .` で CRLF 警告が出なくなったことを確認
4. PR を作成

### ~~タスク2：ローカル環境で起動確認（Windows）~~ ✅ 完了（PR: fix/windows-setup）
- `requirements.txt` に `strands-agents[anthropic]` が抜けていて、デモモードでも起動時に import エラーになっていたので追加
- README を PowerShell 手順に修正（`Activate.ps1`、実行ポリシーの対処、Node.js の前提、`shadcn init` を実行しない注意）
- 確認環境：Windows 11 / Python 3.14 / Node v26。`npm run build` 型エラーなし、`/api/health`・`/api/interview/status`（demo）・`/api/interview/chat` の SSE を確認
- 残課題：`npm audit` で Next.js 同梱の postcss に脆弱性（high）。解消には Next 16 へのメジャー更新が必要 → 別タスクで検討

1. `backend` に venv を作成し `pip install -r requirements.txt`
2. `frontend` で `npm install`
3. 両方を起動し、`/` と `/interview` をデモモードで確認
4. 手順で詰まった点があれば README の「ローカルで動かす」を Windows 向けに修正
   （例：`.\.venv\Scripts\Activate.ps1`、実行ポリシーのエラー対処）

### ~~タスク3：`.env` 対応と本物の Claude での動作確認~~ ✅ 完了（PR: feature/dotenv）
- `backend/app/__init__.py` で `backend/.env` を読む（OS の環境変数を優先）。`.env.example` を追加
- 空の値（`ANTHROPIC_MODEL_ID=` など）でも既定値が使われるように修正
- `interview_log.resulting_confidence` が空だった → 回答のターンで保存された事実のラベルを書き戻す（複数なら一番低いもの）
- JSON 列が日本語を `\u` エスケープで保存していた → そのまま保存（既存データも読める）
- 本物の Claude（claude-sonnet-5-5）で確認用DB を使って会話を確認：
  - ✅ 質問はおおむね1問ずつ、思い出せないときは `offer_choices`、ターンはそこで終わる
  - ✅ ラベル：はっきり答えた→確定、選択肢から選んだ→想起、「たぶん」→推定。`usable_tasks` から推定は除外
  - ⚠️ 残った課題は「4. 注意点・既知の課題」の「インタビュー担当のプロンプト・ツールの課題」を参照
- 未対応：手順5（会話履歴の永続化）。次の「タスク3.5」で扱う

### タスク3.5：インタビュー担当の調整（次にやる）
ブランチ：`fix/interviewer-prompt`

**一部対応済み（PR: fix/interviewer-max-tokens、2026-11-27）**：オーナーが職務経歴書を貼り付けたところ、
出力上限（max_tokens=2048）で応答が切れ、`save_project` 3件が未実行のまま「エラー」で止まった。
- `max_tokens` を 16000 に（`LLM_MAX_TOKENS`）。上限で切れたら最大2回（`LLM_MAX_CONTINUATIONS`）自動で続きを生成し、画面は「続行中」表示
- プロンプト：長い経歴はまずプロジェクト一覧だけ保存 → 1件ずつ詳細確認。貼り付けた文書の情報は `source=document`
- ツールを順番に実行（`SequentialToolExecutor`）。並列だと `save_project` 同時呼び出しでプロジェクトIDが重複していた
- 止まった会話で `jobagent.db` に残ったデータの扱いはオーナーが判断（本物の経歴なので一覧はチャットでのみ提示。リポジトリには書かない）

- 職務経歴書の取り込みは新しいコードで成功（2026-11-27）

残り（上から順に）：
1. ~~**`save_project` の呼び直しで確からしさが下がる問題**~~ ✅ 完了（PR: fix/interviewer-prompt）
   - `factdb.upsert_project`：更新時は渡された項目だけ変更。全体の `confidence` は下げない（上げるのは可）、`source` は変えない。
     低いラベルは項目ごとの欄へ（期間 → `period_confidence`、人数が推定 → `team_size_is_estimate`）。手動修正用に `force=True`
   - 新規作成で期間のラベルが無ければ、全体のラベルに合わせる（推定のプロジェクトの期間が確定にならない）
   - `save_project` ツールの既定値を空に（以前は更新のたびに `confirmed` / `memory` で上書きしていた）。据え置いたら `note` で LLM に伝える
   - プロンプト：更新時は足す項目だけ渡す、人数は `team_size`、概要文に書き足さない
   - pytest を導入（`requirements-dev.txt`、`backend/tests/`）。修正前のコードでは 8件失敗することを確認
2. 選択肢を本文に書く／2問同時に聞く、をプロンプトで調整（オーナーがブラウザで試して気づいた点も合わせて）
3. 必要なら Strands の SessionManager（ファイル保存）で会話履歴を再起動後も残す
4. 確からしさが上がったときに、何をきっかけに上がったかを `interview_log` に残す
5. 項目ごと（人数・期間など）の確からしさを汎用的に持てる仕組みを検討する（例：項目名・ラベル・情報源を持つ別テーブル）。
   方針を決めてから実装する。4 と合わせて設計すると良い

---
（以下、元のタスク3の手順。記録のため残す）
ブランチ：`feature/dotenv`
1. `python-dotenv` を追加し、`backend/.env` を起動時に読む
2. `backend/.env.example` を作る（キーの値は空。`.gitignore` で `.env` は除外済み）
3. オーナーに `backend/.env` へ `ANTHROPIC_API_KEY` を設定してもらう（**キーの値をチャットに貼らせない**）
4. `/interview` で本物のエージェントと会話し、次を確認：
   - 1回に1問になっているか、選択肢がツール（offer_choices）で出るか
   - 確からしさラベルがルール通りか（選択肢から選択→想起、「たぶん」→推定）
   - 不自然な点があれば `prompts.py` を調整
5. 会話履歴が再起動で消える問題は、必要なら Strands の SessionManager（ファイル保存）で対応

### タスク4：フェーズ2 ③マッチング担当＋求人画面
ブランチ：`feature/phase2-matcher`
- DB：`jobs`（求人）と `job_feedback`（👍👎＋理由）テーブルを追加
- 入力：求人本文の手動貼り付け（収集は後のフェーズ）
- ②解析の最小版：求人文 → 構造化（タイトル・会社・年収・必須/歓迎スキル・勤務地・働き方）
- ③マッチング：`usable_*` ビューの事実＋希望条件＋過去のフィードバックから 0〜100点、
  理由（根拠のファクトID付き）とギャップを返す
- 画面：`/jobs`（一覧・貼り付けフォーム・スコアリング中の進行表示）、ダッシュボードの「おすすめ求人」を実データに
- 👍👎 を保存（⑦改善担当の学習材料になる）
- デモモードの台本も用意

### タスク5以降（概要）
- テスト：`services/factdb.py` の pytest、エージェントのツール単体テスト
- フェーズ3：④⑤⑤' 書類作成の掛け合い、`claims` テーブルで根拠を記録、画面でリアルタイム表示
- フェーズ4：①収集（Gmail API）、定期実行、⑦改善担当、Evals、精度グラフを実データに
- フェーズ5：⑥⑧面接系、ログイン（Cognito）、Docker 化、AWS（ECS＋既存RDS）デプロイ、README・構成図・デモ動画

---

## 6. 参考：ファクトDB の主なテーブル
`profile` / `projects` / `tasks`（ownership・initiative）/ `tools` / `project_tools`（depth）/
`achievements`（is_estimate）/ `episodes`（STAR）/ `learnings`（自己学習）/ `evidence`（裏付け資料）/
`interview_log`（session_id・AI提案・本人回答）/ `claims`（書類の一文と根拠）
ビュー：`usable_tasks` `usable_project_tools` `usable_achievements`（推定を除外）、`vague_items`（面談で曖昧と伝える項目）
