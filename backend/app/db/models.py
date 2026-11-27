"""
経歴ファクトDB モデル定義（SQLAlchemy 2.x）

- ローカル開発: SQLite
- AWS（デモ環境）: RDS for PostgreSQL
同じコードで両方に対応する。JSON列は PostgreSQL では JSONB になる。

確からしさラベル（Confidence）
  confirmed : ✅ 確定（明確な記憶 or 資料で確認）
  recalled  : 🔵 想起（AI提案を見て思い出した）
  estimated : 🟡 推定（思い出せない。書類には使わない）
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# PostgreSQL では JSONB、それ以外では JSON
JsonType = JSON().with_variant(JSONB(), "postgresql")

# ------------------------------------------------------------
# 選択肢（CHECK制約で値を縛る。ENUM型より移行が楽）
# ------------------------------------------------------------
CONFIDENCE = ("confirmed", "recalled", "estimated")
SOURCE = ("memory", "document", "ai_suggested")
EMPLOYMENT = ("正社員", "SES", "派遣", "業務委託", "アルバイト", "その他")
PHASE = ("要件定義", "設計", "構築", "開発", "テスト", "運用", "保守", "障害対応", "改善", "その他")
OWNERSHIP = ("主担当", "分担", "補助", "見学のみ")
INITIATIVE = ("自主提案", "指示", "不明")
DEPTH = ("閲覧のみ", "操作", "設定変更", "設計・構築")
TOOL_CATEGORY = (
    "OS", "クラウド", "監視", "言語", "DB", "ミドルウェア",
    "CI/CD", "IaC", "チケット/コミュニケーション", "AI", "その他",
)
EVIDENCE_TYPE = ("スキルシート", "職務経歴書", "メール", "資格", "研修記録", "その他")
EXPRESSION_LEVEL = ("事実", "解釈", "誇張")
VERDICT = ("OK", "要修正", "削除")


def _in(col: str, values: tuple[str, ...], name: str) -> CheckConstraint:
    quoted = ", ".join(f"'{v}'" for v in values)
    return CheckConstraint(f"{col} IN ({quoted})", name=name)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


# ------------------------------------------------------------
# 1. 基本プロフィール
# ------------------------------------------------------------
class Profile(TimestampMixin, Base):
    __tablename__ = "profile"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    summary: Mapped[Optional[str]] = mapped_column(Text)
    desired_roles: Mapped[Optional[list]] = mapped_column(JsonType)        # ["AWS運用", ...]
    desired_conditions: Mapped[Optional[dict]] = mapped_column(JsonType)   # {"remote": true, ...}


# ------------------------------------------------------------
# 2. プロジェクト
# ------------------------------------------------------------
class Project(TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (
        _in("employment_type", EMPLOYMENT, "ck_projects_employment"),
        _in("period_confidence", CONFIDENCE, "ck_projects_period_conf"),
        _in("confidence", CONFIDENCE, "ck_projects_conf"),
        _in("source", SOURCE, "ck_projects_source"),
    )

    id: Mapped[str] = mapped_column(String(20), primary_key=True)          # 例: P003
    company: Mapped[Optional[str]] = mapped_column(String(200))
    client_industry: Mapped[Optional[str]] = mapped_column(String(100))
    employment_type: Mapped[Optional[str]] = mapped_column(String(20))
    start_ym: Mapped[Optional[str]] = mapped_column(String(7))             # 'YYYY-MM'
    end_ym: Mapped[Optional[str]] = mapped_column(String(7))               # NULL = 現在
    period_confidence: Mapped[str] = mapped_column(String(20), default="confirmed")
    title: Mapped[str] = mapped_column(String(200))
    role: Mapped[Optional[str]] = mapped_column(String(200))
    team_size: Mapped[Optional[int]] = mapped_column(Integer)
    team_size_is_estimate: Mapped[bool] = mapped_column(Boolean, default=False)
    summary: Mapped[Optional[str]] = mapped_column(Text)
    confidence: Mapped[str] = mapped_column(String(20), default="confirmed")
    source: Mapped[str] = mapped_column(String(20), default="memory")

    tasks: Mapped[list["Task"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    tools: Mapped[list["ProjectTool"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    achievements: Mapped[list["Achievement"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    episodes: Mapped[list["Episode"]] = relationship(back_populates="project", cascade="all, delete-orphan")
    evidence: Mapped[list["Evidence"]] = relationship(back_populates="project", cascade="all, delete-orphan")


# ------------------------------------------------------------
# 3. 作業内容
# ------------------------------------------------------------
class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = (
        _in("phase", PHASE, "ck_tasks_phase"),
        _in("ownership", OWNERSHIP, "ck_tasks_ownership"),
        _in("initiative", INITIATIVE, "ck_tasks_initiative"),
        _in("confidence", CONFIDENCE, "ck_tasks_conf"),
        _in("source", SOURCE, "ck_tasks_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    phase: Mapped[Optional[str]] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    ownership: Mapped[Optional[str]] = mapped_column(String(20))
    initiative: Mapped[Optional[str]] = mapped_column(String(20))   # 「主導」表現の根拠
    frequency: Mapped[Optional[str]] = mapped_column(String(50))
    confidence: Mapped[str] = mapped_column(String(20), default="confirmed")
    source: Mapped[str] = mapped_column(String(20), default="memory")

    project: Mapped[Project] = relationship(back_populates="tasks")


# ------------------------------------------------------------
# 4. ツールマスタ / プロジェクトで使ったツール
# ------------------------------------------------------------
class Tool(Base):
    __tablename__ = "tools"
    __table_args__ = (_in("category", TOOL_CATEGORY, "ck_tools_category"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    category: Mapped[Optional[str]] = mapped_column(String(50))


class ProjectTool(Base):
    __tablename__ = "project_tools"
    __table_args__ = (
        _in("depth", DEPTH, "ck_pt_depth"),
        _in("confidence", CONFIDENCE, "ck_pt_conf"),
        _in("source", SOURCE, "ck_pt_source"),
    )

    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    tool_id: Mapped[int] = mapped_column(ForeignKey("tools.id"), primary_key=True)
    usage_detail: Mapped[Optional[str]] = mapped_column(Text)
    depth: Mapped[Optional[str]] = mapped_column(String(20))
    confidence: Mapped[str] = mapped_column(String(20), default="confirmed")
    source: Mapped[str] = mapped_column(String(20), default="memory")

    project: Mapped[Project] = relationship(back_populates="tools")
    tool: Mapped[Tool] = relationship()


# ------------------------------------------------------------
# 5. 成果・数字
# ------------------------------------------------------------
class Achievement(Base):
    __tablename__ = "achievements"
    __table_args__ = (
        _in("confidence", CONFIDENCE, "ck_ach_conf"),
        _in("source", SOURCE, "ck_ach_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    description: Mapped[str] = mapped_column(Text)
    metric_value: Mapped[Optional[str]] = mapped_column(String(100))
    is_estimate: Mapped[bool] = mapped_column(Boolean, default=False)   # True なら書類で「約」
    confidence: Mapped[str] = mapped_column(String(20), default="confirmed")
    source: Mapped[str] = mapped_column(String(20), default="memory")

    project: Mapped[Project] = relationship(back_populates="achievements")


# ------------------------------------------------------------
# 6. エピソード（面談用 STAR）
# ------------------------------------------------------------
class Episode(Base):
    __tablename__ = "episodes"
    __table_args__ = (_in("confidence", CONFIDENCE, "ck_ep_conf"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    situation: Mapped[Optional[str]] = mapped_column(Text)
    task: Mapped[Optional[str]] = mapped_column(Text)
    action: Mapped[Optional[str]] = mapped_column(Text)
    result: Mapped[Optional[str]] = mapped_column(Text)
    learned: Mapped[Optional[str]] = mapped_column(Text)
    tags: Mapped[Optional[list]] = mapped_column(JsonType)
    confidence: Mapped[str] = mapped_column(String(20), default="confirmed")

    project: Mapped[Project] = relationship(back_populates="episodes")


# ------------------------------------------------------------
# 7. 学習済みスキル（🟢 実務経験とは別管理）
# ------------------------------------------------------------
class Learning(Base):
    __tablename__ = "learnings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tool_id: Mapped[Optional[int]] = mapped_column(ForeignKey("tools.id"))
    title: Mapped[str] = mapped_column(String(200))
    what_built: Mapped[Optional[str]] = mapped_column(Text)
    repo_url: Mapped[Optional[str]] = mapped_column(String(500))
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    gap_reason: Mapped[Optional[str]] = mapped_column(Text)


# ------------------------------------------------------------
# 8. 裏付け資料
# ------------------------------------------------------------
class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (_in("type", EVIDENCE_TYPE, "ck_ev_type"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[Optional[str]] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    type: Mapped[Optional[str]] = mapped_column(String(20))
    file_path: Mapped[Optional[str]] = mapped_column(String(500))   # ローカルパス or s3://...
    note: Mapped[Optional[str]] = mapped_column(Text)

    project: Mapped[Optional[Project]] = relationship(back_populates="evidence")


# ------------------------------------------------------------
# 9. インタビュー履歴（AI提案と本人の回答を区別して残す）
# ------------------------------------------------------------
class InterviewLog(Base):
    __tablename__ = "interview_log"
    __table_args__ = (_in("resulting_confidence", CONFIDENCE, "ck_il_conf"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    project_id: Mapped[Optional[str]] = mapped_column(ForeignKey("projects.id", ondelete="SET NULL"))
    question: Mapped[str] = mapped_column(Text)
    ai_suggestions: Mapped[Optional[list]] = mapped_column(JsonType)
    user_answer: Mapped[Optional[str]] = mapped_column(Text)
    resulting_confidence: Mapped[Optional[str]] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ------------------------------------------------------------
# 10. 書類の主張と根拠（⑤ 事実確認担当が使う）
# ------------------------------------------------------------
class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (
        _in("expression_level", EXPRESSION_LEVEL, "ck_claims_level"),
        _in("verdict", VERDICT, "ck_claims_verdict"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(String(100))
    sentence: Mapped[str] = mapped_column(Text)
    fact_refs: Mapped[Optional[list]] = mapped_column(JsonType)   # [{"table":"tasks","id":12}]
    expression_level: Mapped[Optional[str]] = mapped_column(String(10))
    verdict: Mapped[Optional[str]] = mapped_column(String(10))
    reviewer_note: Mapped[Optional[str]] = mapped_column(Text)


# ------------------------------------------------------------
# 11. 求人（フェーズ2：手動で貼り付けた求人。スクレイピングはしない）
# ------------------------------------------------------------
JOB_STATUS = ("new", "reviewing", "drafting", "applied", "archived")
JOB_SOURCE = ("manual", "alert_mail", "rss", "api")
RATING = ("up", "down")


class Job(TimestampMixin, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        _in("status", JOB_STATUS, "ck_jobs_status"),
        _in("source", JOB_SOURCE, "ck_jobs_source"),
    )

    id: Mapped[str] = mapped_column(String(20), primary_key=True)          # 例: J001
    source: Mapped[str] = mapped_column(String(20), default="manual")
    raw_text: Mapped[str] = mapped_column(Text)                            # 貼り付けた求人の本文（そのまま残す）
    # ②解析担当が整理した項目（読み取れなければ空）
    title: Mapped[Optional[str]] = mapped_column(String(200))
    company: Mapped[Optional[str]] = mapped_column(String(200))
    location: Mapped[Optional[str]] = mapped_column(String(200))
    work_style: Mapped[Optional[str]] = mapped_column(String(100))        # 例: フルリモート
    employment_type: Mapped[Optional[str]] = mapped_column(String(50))
    salary_text: Mapped[Optional[str]] = mapped_column(String(100))       # 例: 550〜700万円
    salary_min: Mapped[Optional[int]] = mapped_column(Integer)            # 万円
    salary_max: Mapped[Optional[int]] = mapped_column(Integer)            # 万円
    required_skills: Mapped[Optional[list]] = mapped_column(JsonType)     # ["AWS運用", ...]
    preferred_skills: Mapped[Optional[list]] = mapped_column(JsonType)
    summary: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="new")

    matches: Mapped[list["JobMatch"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="JobMatch.id"
    )
    feedback: Mapped[list["JobFeedback"]] = relationship(
        back_populates="job", cascade="all, delete-orphan", order_by="JobFeedback.id"
    )


class JobMatch(Base):
    """③マッチング担当の採点。採点し直すたびに1行増える（最新の行を画面に出す。履歴は精度の検証に使う）"""

    __tablename__ = "job_matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    score: Mapped[int] = mapped_column(Integer)                            # 0〜100
    summary: Mapped[Optional[str]] = mapped_column(Text)                   # 一言の評価
    # 合う理由。根拠の事実が必須：[{"text": "...", "facts": ["task:12", "tool:P001:3"]}]
    reasons: Mapped[Optional[list]] = mapped_column(JsonType)
    # 足りない点：[{"text": "...", "kind": "missing|learning|vague", "facts": [...]}]
    gaps: Mapped[Optional[list]] = mapped_column(JsonType)
    dropped_reasons: Mapped[int] = mapped_column(Integer, default=0)       # 根拠が無いので捨てた理由の数
    model: Mapped[Optional[str]] = mapped_column(String(100))              # 採点したモデル（demo / claude-...）
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    job: Mapped[Job] = relationship(back_populates="matches")


class JobFeedback(Base):
    """👍👎 と理由（⑦改善担当の学習材料。次の採点のプロンプトにも渡す）"""

    __tablename__ = "job_feedback"
    __table_args__ = (_in("rating", RATING, "ck_jf_rating"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(ForeignKey("jobs.id", ondelete="CASCADE"), index=True)
    rating: Mapped[str] = mapped_column(String(10))
    reason: Mapped[Optional[str]] = mapped_column(Text)
    score_at_time: Mapped[Optional[int]] = mapped_column(Integer)          # 評価したときの点数（精度の計算用）
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    job: Mapped[Job] = relationship(back_populates="feedback")
