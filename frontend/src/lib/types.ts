/**
 * 【TypeScript基本①：型】
 * ------------------------------------------------------------
 * APIから届くデータの「形」をここで定義する。
 * バックエンド（FastAPI）の Pydantic モデルと1対1で対応させる。
 *   backend/app/schemas.py ⇔ このファイル
 *
 * 型を書いておくと…
 *   - job.scor のような打ち間違いをエディタが即座に赤線で教えてくれる
 *   - job. と打つだけで、使える項目の候補が出る
 *   - バックエンドの変更で画面が壊れたら、ビルド時に気づける
 */

// ── ユニオン型：決まった文字列のどれか1つだけ許す ──────────────
// "running" | "idle" | "error" 以外を入れるとエラーになる
export type AgentStatus = "running" | "idle" | "waiting" | "error";

// エージェントの種類（DB設計の①〜⑨に対応）
export type AgentKind =
  | "collector" // ① 収集
  | "parser" // ② 解析
  | "matcher" // ③ マッチング
  | "writer" // ④ 書類作成
  | "fact_checker" // ⑤ 事実確認
  | "recruiter" // ⑤' 採用担当役
  | "coach" // ⑥ 面接コーチ
  | "improver" // ⑦ 改善担当
  | "interview_prep" // ⑧ 面談準備
  | "interviewer"; // ⑨ 経歴インタビュー

// ── type でオブジェクトの形を定義 ────────────────────────────
export type Metric = {
  label: string;
  value: string;
  delta?: string; // ? は「あってもなくてもよい」（オプション）
  trend?: "up" | "down" | "flat";
  hint: string;
};

export type JobPosting = {
  id: string;
  title: string;
  company: string;
  location: string;
  workStyle: string; // 例: "リモート週3"
  salary: string; // 例: "550〜700万円"
  score: number; // 0〜100
  reasons: string[]; // string の配列
  gaps: string[];
  tags: string[];
  status: "new" | "reviewing" | "drafting" | "applied";
  postedAt: string; // ISO 8601 の日時文字列
};

// ── 求人採点（/jobs）用。backend/app/schemas.py の JobItem などと対応 ──
// 採点の根拠にした経歴の事実。ref は "task:12" のような参照ID
export type FactRef = {
  ref: string;
  label: string;
  // job=求人の本文 / company=企業の公式サイトの整理（どちらも志望動機などの根拠。経験の根拠ではない）
  kind: "usable" | "learning" | "vague" | "job" | "company";
};

export type ReasonDetail = { text: string; facts: FactRef[] };

export type GapKind = "missing" | "learning" | "vague"; // 経験なし / 自己学習で補える / 推定の事実のみ
export type GapDetail = { text: string; kind: GapKind; facts: FactRef[] };

export type JobFeedbackInfo = { rating: "up" | "down"; reason?: string | null };

// 【TypeScript基本】交差型（&）：JobPosting の項目に、さらに項目を足した型を作る
export type JobItem = JobPosting & {
  scored: boolean;
  matchSummary?: string | null;
  reasonDetails: ReasonDetail[];
  gapDetails: GapDetail[];
  droppedReasons: number; // 根拠が無いので捨てた理由の数
  requiredSkills: string[];
  preferredSkills: string[];
  employmentType?: string | null;
  summary?: string | null;
  feedback?: JobFeedbackInfo | null;
  scoredAt?: string | null;
  scoredBy?: string | null;
};

export type JobStatus = JobPosting["status"] | "archived";

export type JobSample = { label: string; text: string };

// 希望条件（/preferences）。backend/app/schemas.py の Preferences と対応。求人の採点だけに使う
export const WORK_STYLES = ["フルリモート", "リモート併用", "出社"] as const;
export const EMPLOYMENT_PREFS = ["正社員", "契約社員", "業務委託", "派遣"] as const;
export type Preferences = {
  desiredRoles: string[];
  salaryMin: number | null; // 年収の下限（万円）
  workStyles: (typeof WORK_STYLES)[number][];
  locations: string[];
  employmentTypes: (typeof EMPLOYMENT_PREFS)[number][];
  notes: string | null;
};

// 求人の採点の進み具合（SSE で届く）。backend/app/agents/matcher/runner.py と対応
export type JobEvent =
  | { type: "created"; jobId: string }
  | { type: "status"; step: "reading" | "checking"; message: string }
  | { type: "job"; job: JobItem }
  | { type: "error"; message: string }
  | { type: "done" };

export type AgentInfo = {
  kind: AgentKind;
  name: string;
  status: AgentStatus;
  lastRun: string;
};

export type ActivityEvent = {
  id: string;
  agent: AgentKind;
  agentName: string;
  message: string;
  verdict?: "ok" | "rejected" | "info";
  at: string;
};

export type AccuracyPoint = {
  week: string;
  accuracy: number;
  feedbackCount: number;
};

// インタビューの進み具合（ダッシュボードの入口カード用）。backend の InterviewProgress と対応
export type InterviewProgress = {
  completeness: number; // 経歴DBの充実度 0〜100
  filledItems: number;
  totalItems: number;
  nextQuestion: string; // 次に聞きたいことの予告
  nextTopic: string; // 例: "チーム人数"
  projectId: string | null;
};

// profile テーブルの名前。未登録なら null
// 【TypeScript基本①】string | null は「文字列か、値なし（null）のどちらか」。
// null かもしれない値は、使う前に if (name) などで確かめないとビルドで怒られる
export type Profile = { name: string | null };

// ── 画面全体で使うデータをまとめた型 ─────────────────────────
export type DashboardData = {
  user: { name: string | null; targetRole: string | null }; // targetRole：希望条件の希望職種の先頭
  metrics: Metric[];
  jobs: JobPosting[];
  agents: AgentInfo[];
  activity: ActivityEvent[];
  accuracy: AccuracyPoint[];
  factDb: { confirmed: number; recalled: number; estimated: number; learned: number };
  interview: InterviewProgress;
};

// ============================================================
// 経歴インタビュー（フェーズ1）
// ============================================================
export type Confidence = "confirmed" | "recalled" | "estimated";

// サーバーから SSE で届くイベント。
// type の値によって中身の形が変わる「判別可能なユニオン型」。
// if (ev.type === "choices") と書くと、その中では ev.options が使えるようになる。
export type InterviewEvent =
  | { type: "text"; delta: string }
  | { type: "tool"; name: string }
  | {
      type: "saved";
      kind: "project" | "task" | "tool" | "achievement" | "episode";
      label: string;
      confidence: Confidence | null;
      confidenceLabel: string;
      projectId: string | null;
      // 作業の自主性（自主提案 / 指示 / 不明）。作業以外の保存では null
      initiative?: string | null;
      // どの事実か（画面からラベルを直すときに使う。ツールは「P001:3」）。古い会話の記録には無い
      entityId?: string | null;
      source?: string | null;
      // AI が決まっていない値で断られ、選び直して保存したときだけ入る
      relabeled?: Relabeled | null;
      // 本人が画面からラベルを直したことがある（保存した会話を戻したときだけ入る）
      reviewed?: boolean;
    }
  // purpose：recall＝思い出すヒント（選ぶと「想起」）／select＝答えの種類が決まった質問（選ぶと「確定」）
  | { type: "choices"; question: string; options: string[]; allowMultiple: boolean; purpose?: "recall" | "select" }
  // 応答が出力上限で切れたので、サーバーが自動で続きを生成している（エラーではない）
  | { type: "continuing"; attempt: number; maxAttempts: number }
  | { type: "error"; message: string }
  | { type: "done" };

// AI が指定したラベル・情報源と、保存した値が違うこと（backend の tools._done と対応）
// reason：invalid＝決まっていない値で断られ、AI が選び直した／ai_suggested＝選択肢から選んだ回答なので確定を想起に下げた
// （古い会話の保存データには reason が無いので、無ければ invalid として扱う）
export type Relabeled = {
  field: "confidence" | "source" | "period_confidence";
  rejected: string; // AI が最初に渡した値
  saved: string | null; // 保存した値
  savedLabel: string;
  reason?: "invalid" | "ai_suggested";
};

// 本人が画面からラベルを直した結果（PUT /api/factdb/facts/{kind}/{entityId}/label。schemas.FactLabelUpdated）
export type FactLabelUpdated = {
  kind: string;
  entityId: string;
  confidence: Confidence;
  confidenceLabel: string;
};

// 画面に並べるチャットのメッセージ
export type SavedFact = Extract<InterviewEvent, { type: "saved" }>;
export type ChoicesPrompt = Extract<InterviewEvent, { type: "choices" }>;

// 保存した会話（GET /api/interview/sessions/{id}/messages）。backend の runner.history_to_chat と対応
export type HistoryMessage =
  | { role: "user"; text: string }
  | { role: "assistant"; text: string; saved: SavedFact[]; choices: ChoicesPrompt | null };

export type ChatMessage =
  | { id: string; role: "user"; text: string }
  | {
      id: string;
      role: "assistant";
      text: string;
      saved: SavedFact[];
      choices: ChoicesPrompt | null;
      activeTool: string | null;
      // 続きを生成中なら { attempt: 1, maxAttempts: 2 } のように入る。生成が再開したら null に戻す
      continuing: { attempt: number; maxAttempts: number } | null;
      error: string | null;
      streaming: boolean;
    };

// 右パネルに表示する経歴
export type FactTask = {
  id: number;
  description: string;
  phase: string | null;
  ownership: string | null;
  initiative: string | null;
  confidence: Confidence;
  source: string;
};

export type FactTool = {
  name: string;
  category: string | null;
  depth: string | null;
  usageDetail: string | null;
  confidence: Confidence;
  source: string;
};

export type FactAchievement = {
  id: number;
  description: string;
  metricValue: string | null;
  isEstimate: boolean;
  confidence: Confidence;
};

// 項目ごとのラベル（全体のラベルと違う項目だけ）。approximate=概数（書類では「約」を付ける）
export type FieldLabel = { confidence: Confidence; approximate: boolean };

export type FactProject = {
  id: string;
  title: string;
  company: string | null;
  employmentType: string | null;
  startYm: string | null;
  endYm: string | null;
  periodConfidence: Confidence | null;
  role: string | null;
  teamSize: number | null;
  confidence: Confidence;
  // 【TypeScript基本】Partial<Record<K, V>>：K のどの名前でも「あってもなくてもよい」辞書
  fieldLabels: Partial<Record<"period" | "company" | "clientIndustry" | "employmentType" | "role" | "teamSize" | "summary", FieldLabel>>;
  tasks: FactTask[];
  tools: FactTool[];
  achievements: FactAchievement[];
  episodes: { id: number; title: string; confidence: Confidence }[];
};

export type LlmProvider = "demo" | "anthropic" | "bedrock";

// ------------------------------------------------------------
// 応募書類（フェーズ3）。backend/app/schemas.py の DocumentItem と対応
// ------------------------------------------------------------
export type DocKind = "pr_motivation" | "resume_apply" | "resume_interview";

export type DocumentSentence = {
  text: string;
  facts: FactRef[]; // 根拠の事実（意欲・志望の文は空のことがある）
  aspiration: boolean;
  level: "事実" | "解釈" | "誇張" | null;
};

export type DocumentSection = {
  heading: string;
  project: string | null;
  sentences: DocumentSentence[];
};

// 企業研究（公式サイトの1ページ、または貼り付けた本文から整理した、求める人物像など）
export type CompanyInfo = {
  id: number;
  url: string | null; // 貼り付けのときは null
  pageTitle: string | null;
  company: string;
  business: string;
  idealCandidate: string[];
  values: string[];
  keywords: string[];
};

export type DocumentItem = {
  id: string;
  kind: DocKind;
  title: string;
  jobId: string | null;
  targetRole: string | null;
  status: "drafting" | "done" | "failed";
  sections: DocumentSection[];
  rounds: number;
  droppedSentences: number;
  error: string | null;
  model: string | null;
  createdAt: string | null;
  companyUrl: string | null;
  company: CompanyInfo | null; // 企業研究（無ければ null）
};

// 書類作成の掛け合いで、画面（SSE）に流れてくるイベント（backend/app/agents/documents/runner.py の先頭と対応）
export type DebateAgent = "parser" | "writer" | "fact_checker" | "recruiter";

export type DraftSentenceView = {
  id: string; // 「見出し番号-文番号」（例：2-3）
  text: string;
  facts: string[]; // 書く役が付けた参照ID（そのまま）
  aspiration: boolean;
  refs: FactRef[]; // そのうち、使ってよい事実として確かめられたもの
  problem: string | null; // 機械の確認で見つかった問題（根拠なし など）
};

export type DraftSectionView = { heading: string; project: string | null; sentences: DraftSentenceView[] };

export type SentenceCheck = {
  id: string;
  expressionLevel: "事実" | "解釈" | "誇張" | null;
  verdict: "OK" | "要修正" | "削除";
  note: string;
};

export type ReviewComment = { target: string; comment: string; facts: string[] };

export type DocumentEvent =
  | { type: "created"; documentId: string }
  | { type: "status"; agent: DebateAgent; round: number; message: string }
  | { type: "company"; company: CompanyInfo }
  | { type: "notice"; message: string }
  | { type: "draft"; round: number; sections: DraftSectionView[] }
  | { type: "check"; round: number; rejected: number; checks: SentenceCheck[] }
  | { type: "review"; round: number; satisfied: boolean; verdictLine: string; comments: ReviewComment[] }
  | { type: "document"; document: DocumentItem }
  | { type: "error"; message: string }
  | { type: "done" };

// 書類を作るときに送るもの（backend/app/api/documents.py の CreateDocumentRequest と対応）
export type CreateDocumentInput = {
  kind: DocKind;
  jobId: string | null;
  targetRole: string | null;
  companyUrl: string | null;
  companyText: string | null;
};

// ── 自己学習（/learning。backend/app/schemas.py の LearningItem などと対応） ──
// プログラムが見つけた AI の痕跡（name：Claude Code など / evidence：CLAUDE.md、コミット12件に記録 など）
export type AiEvidence = { name: string; evidence: string[] };

// リポジトリの解析結果（LLM の整理 ＋ プログラムで確かめた事実）
export type RepoAnalysis = {
  fullName: string;
  htmlUrl: string;
  private: boolean;
  description: string;
  languages: string[];
  commitCount: number;
  period: string;
  owner: string;
  fork: boolean;
  ownCommits: number | null; // 直近の中の本人のコミット数（null：本人が分からない / 0：他の人のリポジトリ）
  sampledCommits: number;
  authorship: string; // 「本人のコミット：直近40件のうち38件」など
  summary: string;
  features: string[];
  technologies: string[];
  learned: string[];
  aiUsage: string;
  aiEvidence: { codingAgents: AiEvidence[]; agentFrameworks: AiEvidence[] };
};

export type LearningLink = {
  id: number;
  url: string;
  isGithub: boolean; // GitHub のリポジトリなら解析できる
  analysis: RepoAnalysis | null;
  analysisError: string | null;
  analyzedAt: string | null;
};

export type LearningItem = {
  id: number;
  title: string;
  whatBuilt: string | null; // 内容（何を学び、何を作ったか）
  period: string | null; // 時期（自由入力）
  links: LearningLink[];
};

// 作る・直すときに送るもの（backend/app/api/learnings.py の LearningInput と対応）
export type LearningInput = {
  title: string;
  whatBuilt: string | null;
  period: string | null;
  urls: string[];
};
