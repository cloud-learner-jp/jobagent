# 引き継ぎメモ（HANDOFF）

claude.ai のチャットで設計・実装してきた内容を、Claude Code に引き継ぐためのメモ。
**Claude Code はこのファイルの「次のタスク」を上から順に進める。** 終わったら更新すること。

最終更新：2026-11-26（フェーズ1完了、GitHub 初回 push 済み、タスク1・2完了）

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
  - 確からしさラベル判定、インタビュー履歴（AI提案と本人回答の対応）を `interview_log` に保存
  - ダッシュボードの経歴DB集計は実DBから取得（その他の数字はまだデモデータ）

### 注意点・既知の課題
- **動作確認はデモモードのみ**。本物の Claude（ANTHROPIC_API_KEY）ではまだ会話を試していない。
- 環境変数は OS の環境変数からしか読まない（`.env` を読む仕組みがまだ無い）。
- エージェントの会話履歴はメモリ上（サーバー再起動で消える）。DB の事実は残る。
- `components/ui/` は shadcn/ui を手作りで再現したもの（作成環境から shadcn のレジストリに接続できなかったため）。
- テストコードがまだ無い。

---

## 5. 次のタスク（上から順に）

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

### タスク3：`.env` 対応と本物の Claude での動作確認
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
