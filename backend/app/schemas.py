"""
API のレスポンスの形（Pydantic モデル）

frontend/src/lib/types.ts と 1対1 で対応させる。
JSON のキーは camelCase（TypeScript 側の慣習）、Python 側は snake_case で書けるように
alias_generator で自動変換している。
"""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


AgentStatus = Literal["running", "idle", "waiting", "error"]
AgentKind = Literal[
    "collector", "parser", "matcher", "writer", "fact_checker",
    "recruiter", "coach", "improver", "interview_prep", "interviewer",
]


class Metric(CamelModel):
    label: str
    value: str
    delta: Optional[str] = None
    trend: Optional[Literal["up", "down", "flat"]] = None
    hint: str


class JobPosting(CamelModel):
    id: str
    title: str
    company: str
    location: str
    work_style: str
    salary: str
    score: int
    reasons: list[str]
    gaps: list[str]
    tags: list[str]
    status: Literal["new", "reviewing", "drafting", "applied"]
    posted_at: str


class FactRef(CamelModel):
    """採点の根拠にした経歴の事実（例：ref="task:12", label="P001 作業：手順書の作成"）"""
    ref: str
    label: str
    # job=求人の本文 / company=企業の公式サイトの整理（どちらも志望動機などの根拠。経験の根拠ではない）
    kind: Literal["usable", "learning", "vague", "job", "company"]


class ReasonDetail(CamelModel):
    text: str
    facts: list[FactRef]          # 1つ以上（根拠の無い理由は保存されない）


class GapDetail(CamelModel):
    text: str
    kind: Literal["missing", "learning", "vague"]   # 経験なし / 自己学習で補える / 推定の事実のみ
    facts: list[FactRef]


class JobFeedbackInfo(CamelModel):
    rating: Literal["up", "down"]
    reason: Optional[str] = None


class JobItem(JobPosting):
    """求人採点（/jobs）用。ダッシュボードの JobPosting に詳しい情報を足したもの"""
    scored: bool
    match_summary: Optional[str] = None
    reason_details: list[ReasonDetail]
    gap_details: list[GapDetail]
    dropped_reasons: int            # 根拠が無いので捨てた理由の数
    required_skills: list[str]
    preferred_skills: list[str]
    employment_type: Optional[str] = None
    summary: Optional[str] = None
    feedback: Optional[JobFeedbackInfo] = None
    scored_at: Optional[str] = None
    scored_by: Optional[str] = None   # 採点したモデル（demo / claude-...）


class JobSample(CamelModel):
    label: str
    text: str


class AgentInfo(CamelModel):
    kind: AgentKind
    name: str
    status: AgentStatus
    last_run: str


class ActivityEvent(CamelModel):
    id: str
    agent: AgentKind
    agent_name: str
    message: str
    verdict: Optional[Literal["ok", "rejected", "info"]] = None
    at: str


class AccuracyPoint(CamelModel):
    week: str
    accuracy: int
    feedback_count: int


class User(CamelModel):
    name: Optional[str] = None   # profile テーブルの名前。未登録なら None（画面では名前を省く）
    target_role: Optional[str] = None   # 希望条件の希望職種の先頭。未設定なら None


class Profile(CamelModel):
    name: Optional[str] = None


class Preferences(CamelModel):
    """希望条件（/preferences）。求人の採点だけに使い、応募書類には使わない"""
    desired_roles: list[str] = []
    salary_min: Optional[int] = None          # 年収の下限（万円）
    work_styles: list[Literal["フルリモート", "リモート併用", "出社"]] = []
    locations: list[str] = []
    employment_types: list[Literal["正社員", "契約社員", "業務委託", "派遣"]] = []
    notes: Optional[str] = None               # 重視すること・避けたいこと


class InterviewProgress(CamelModel):
    completeness: int           # 経歴DBの充実度 0〜100
    filled_items: int
    total_items: int
    next_question: str          # 次に聞きたいことの予告
    next_topic: str             # 例: チーム人数
    project_id: Optional[str] = None


class FactDbSummary(CamelModel):
    confirmed: int
    recalled: int
    estimated: int
    learned: int


class DashboardData(CamelModel):
    user: User
    metrics: list[Metric]
    jobs: list[JobPosting]
    agents: list[AgentInfo]
    activity: list[ActivityEvent]
    accuracy: list[AccuracyPoint]
    fact_db: FactDbSummary
    interview: InterviewProgress


# ------------------------------------------------------------
# 応募書類（フェーズ3）
# ------------------------------------------------------------
DocKind = Literal["pr_motivation", "resume_apply", "resume_interview"]


class DocumentSentence(CamelModel):
    text: str
    facts: list[FactRef]           # 根拠の事実（aspiration の文は空のことがある）
    aspiration: bool = False       # 意欲・志望の文（経験を述べない）
    level: Optional[Literal["事実", "解釈", "誇張"]] = None   # 事実確認担当の判定


class DocumentSection(CamelModel):
    heading: str
    project: Optional[str] = None  # プロジェクトの見出しなら P001 など
    sentences: list[DocumentSentence]


class CompanyInfo(CamelModel):
    """企業研究（公式サイトの1ページ、または貼り付けた本文から整理した、求める人物像など）"""
    id: int
    url: Optional[str] = None      # 貼り付けのときは None
    page_title: Optional[str] = None
    company: str
    business: str
    ideal_candidate: list[str]
    values: list[str]
    keywords: list[str]


class DocumentItem(CamelModel):
    id: str
    kind: DocKind
    title: str
    job_id: Optional[str] = None
    target_role: Optional[str] = None
    status: Literal["drafting", "done", "failed"]
    sections: list[DocumentSection]
    rounds: int                    # 掛け合いの往復数
    dropped_sentences: int         # 根拠が無い・誇張で外した文の数
    error: Optional[str] = None
    model: Optional[str] = None
    created_at: Optional[str] = None
    company_url: Optional[str] = None
    company: Optional[CompanyInfo] = None   # 企業研究（無ければ None）


# ------------------------------------------------------------
# 自己学習（/learning。実務経験とは分けて、書類の「自己研鑽」の欄に使う）
# ------------------------------------------------------------
class AiEvidence(CamelModel):
    """プログラムが見つけた AI の痕跡（name：Claude Code など / evidence：CLAUDE.md、コミット12件に記録 など）"""
    name: str
    evidence: list[str]


class RepoAiEvidence(CamelModel):
    coding_agents: list[AiEvidence] = []      # AI コーディングエージェントを使って開発した痕跡
    agent_frameworks: list[AiEvidence] = []   # AI エージェント・LLM のライブラリを使った痕跡


class RepoAnalysis(CamelModel):
    """リポジトリの解析結果（LLM の整理 ＋ プログラムで確かめた事実）"""
    full_name: str
    html_url: str
    private: bool
    description: str = ""
    languages: list[str] = []
    commit_count: int = 0
    period: str = ""
    owner: str = ""
    fork: bool = False
    own_commits: Optional[int] = None   # 直近の中の本人のコミット数（None：本人が分からない / 0：他の人のリポジトリ）
    sampled_commits: int = 0
    authorship: str = ""                # 「本人のコミット：直近40件のうち38件」など
    summary: str
    features: list[str] = []
    technologies: list[str] = []
    learned: list[str] = []
    ai_usage: str = ""
    ai_evidence: RepoAiEvidence = RepoAiEvidence()


class LearningLinkItem(CamelModel):
    id: int
    url: str
    is_github: bool                     # GitHub のリポジトリなら解析できる
    analysis: Optional[RepoAnalysis] = None
    analysis_error: Optional[str] = None
    analyzed_at: Optional[str] = None


class LearningItem(CamelModel):
    id: int
    title: str
    what_built: Optional[str] = None    # 内容（何を学び、何を作ったか）
    period: Optional[str] = None        # 時期（自由入力。例：2026-09〜現在）
    links: list[LearningLinkItem] = []


# ------------------------------------------------------------
# 本人が画面からラベルを直す（PUT /api/factdb/facts/{kind}/{entity_id}/label）
# ------------------------------------------------------------
class FactLabelUpdate(CamelModel):
    confidence: Literal["confirmed", "recalled", "estimated"]
    session_id: Optional[str] = None   # インタビュー中に直したなら、その会話の ID（記録に残す）


class FactLabelUpdated(CamelModel):
    kind: str
    entity_id: str
    confidence: str
    confidence_label: str
