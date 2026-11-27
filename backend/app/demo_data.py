"""
デモ用データ（架空の人物・企業）

バックエンドから返していることが分かるよう、フロントのモックと少しだけ内容を変えている
（ユーザー名の後ろに "(API)" が付く）。
経歴ファクトDBの集計（factDb）・インタビューの進み具合（interview）・ユーザー名（profile）は、実際のDBから読む。
"""
from app.db.session import SessionLocal
from app.services.factdb import confidence_summary, interview_progress, profile_name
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
    return DashboardData(
        user=User(name=name, target_role="AWSクラウドエンジニア"),
        metrics=[
            Metric(label="今日の新着", value="12", delta="+4", trend="up", hint="昨日比"),
            Metric(label="おすすめ", value="3", delta="80点以上", trend="flat", hint="マッチ度"),
            Metric(label="応募中", value="5", delta="書類通過 2", trend="up", hint="進行中"),
            Metric(label="マッチ精度", value="78%", delta="+6pt", trend="up", hint="先週比"),
        ],
        jobs=[
            JobPosting(
                id="J-1042", title="AWSクラウド運用エンジニア", company="株式会社サンプルクラウド",
                location="東京・品川", work_style="リモート週3", salary="550〜700万円", score=87,
                reasons=["CloudWatch運用の実務経験が一致", "SESでの客先常駐経験を評価"],
                gaps=["Terraformは学習中（🟢で補強可能）"], tags=["AWS", "運用", "SRE"],
                status="new", posted_at="2026-11-26T06:00:00+09:00",
            ),
            JobPosting(
                id="J-1038", title="生成AI導入支援エンジニア", company="デモ商事株式会社",
                location="大阪", work_style="フルリモート", salary="600〜800万円", score=81,
                reasons=["Bedrockの学習実績", "業務改善の経験が求人の重点と一致"],
                gaps=["顧客折衝の実績をエピソード化すると有利"], tags=["生成AI", "Bedrock", "DX"],
                status="drafting", posted_at="2026-11-25T18:20:00+09:00",
            ),
            JobPosting(
                id="J-1031", title="インフラエンジニア（クラウド移行）", company="テックサンプル株式会社",
                location="東京・渋谷", work_style="ハイブリッド", salary="500〜650万円", score=72,
                reasons=["Linux運用経験", "AWS基礎知識"],
                gaps=["移行プロジェクトの経験なし", "IaC必須"], tags=["AWS", "移行", "IaC"],
                status="reviewing", posted_at="2026-11-25T09:10:00+09:00",
            ),
        ],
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
