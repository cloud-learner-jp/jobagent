"""
デモ用データ（架空の人物・企業）

バックエンドから返していることが分かるよう、フロントのモックと少しだけ内容を変えている
（ユーザー名の後ろに "(API)" が付く）。
経歴ファクトDBの集計（factDb）・インタビューの進み具合（interview）・ユーザー名（profile）・
求人（jobs）と求人の件数（metrics の「今日の新着」「おすすめ」「応募中」）は、実際のDBから読む。
「マッチ精度」と精度のグラフ・エージェントの動き は、まだ架空のデータ（フェーズ4で実データにする）。
"""
from app.db.session import SessionLocal
from app.services import jobs as job_service
from app.services.factdb import confidence_summary, get_preferences, interview_progress, profile_name
from app.schemas import (
    AccuracyPoint,
    ActivityEvent,
    AgentInfo,
    DashboardData,
    FactDbSummary,
    InterviewProgress,
    JobPosting,
    Metric,
    User,
)


def build_dashboard() -> DashboardData:
    with SessionLocal() as db:
        name = profile_name(db)
        progress = InterviewProgress(**interview_progress(db))
        counts = job_service.count_jobs(db)
        roles = get_preferences(db)["desired_roles"]
        # おすすめ求人：採点済みの上位3件（一覧は点数の高い順）
        top_jobs = [
            JobPosting.model_validate(job_service.job_to_dict(j))
            for j in job_service.list_jobs(db)
            if job_service.latest_match(j)
        ][:3]
    return DashboardData(
        user=User(name=name, target_role=roles[0] if roles else None),
        metrics=[
            Metric(label="今日の新着", value=str(counts["today"]), delta=f"全{counts['total']}件", trend="flat", hint="登録した求人"),
            Metric(label="おすすめ", value=str(counts["recommended"]), delta="80点以上", trend="flat", hint="マッチ度"),
            Metric(label="応募中", value=str(counts["applied"]), delta=None, trend=None, hint="応募済みの求人"),
            Metric(label="マッチ精度", value="78%", delta="+6pt", trend="up", hint="先週比"),
        ],
        jobs=top_jobs,
        agents=[
            AgentInfo(kind="collector", name="収集", status="idle", last_run="06:00"),
            AgentInfo(kind="matcher", name="マッチング", status="idle", last_run="06:04"),
            AgentInfo(kind="writer", name="書類作成", status="running", last_run="実行中"),
            AgentInfo(kind="fact_checker", name="事実確認", status="waiting", last_run="待機"),
            AgentInfo(kind="recruiter", name="採用担当役", status="waiting", last_run="待機"),
            AgentInfo(kind="improver", name="改善", status="idle", last_run="月 03:00"),
        ],
        activity=[
            ActivityEvent(id="a6", agent="writer", agent_name="書類作成", message="J-1038 の志望動機 v4 を作成中…", verdict="info", at="09:16"),
            ActivityEvent(id="a5", agent="recruiter", agent_name="採用担当役", message="「成果の数字が弱い」と差し戻し", verdict="rejected", at="09:15"),
            ActivityEvent(id="a4", agent="fact_checker", agent_name="事実確認", message="「設計を主導」は根拠なし → 「運用改善を提案」に修正", verdict="rejected", at="09:13"),
            ActivityEvent(id="a3", agent="writer", agent_name="書類作成", message="J-1038 向け職務経歴の下書き v2 を作成", verdict="info", at="09:12"),
            ActivityEvent(id="a2", agent="matcher", agent_name="マッチング", message="12件を評価し 3件を推薦（最高 87点）", verdict="ok", at="06:04"),
            ActivityEvent(id="a1", agent="collector", agent_name="収集", message="求人アラートメールから新着 12件を取得", verdict="ok", at="06:00"),
        ],
        accuracy=[
            AccuracyPoint(week=f"W{i + 1}", accuracy=a, feedback_count=c)
            for i, (a, c) in enumerate([(52, 8), (58, 14), (61, 19), (66, 27), (70, 33), (72, 41), (78, 50)])
        ],
        fact_db=_fact_db_summary(),
        interview=progress,
    )


def _fact_db_summary() -> FactDbSummary:
    with SessionLocal() as db:
        return FactDbSummary(**confidence_summary(db))
