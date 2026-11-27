/**
 * ダッシュボード画面
 * ------------------------------------------------------------
 * これは「サーバーコンポーネント」。async 関数にできるので、
 * 画面を作る前に await で API からデータを取ってこられる。
 *   ① types.ts（型） → ② components（部品） → ③ api.ts（fetch）
 * の3つがここで合流する。
 */
import Link from "next/link";
import { Activity, Database, LineChart, Workflow, Info } from "lucide-react";
import { getDashboard } from "@/lib/api";
import { MetricCard } from "@/components/dashboard/metric-card";
import { JobCard } from "@/components/dashboard/job-card";
import { AgentPipeline } from "@/components/dashboard/agent-pipeline";
import { ActivityFeed } from "@/components/dashboard/activity-feed";
import { AccuracyChart } from "@/components/dashboard/accuracy-chart";
import { FactDbCard } from "@/components/dashboard/fact-db-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AppShell } from "@/components/layout/app-shell";
import { StatusPill } from "@/components/layout/app-header";
import { Greeting } from "@/components/dashboard/greeting";
import { InterviewEntryCard } from "@/components/dashboard/interview-entry-card";
import { FadeIn } from "@/components/motion/fade-in";
import { CountUp } from "@/components/motion/count-up";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  // ③ fetch：APIからデータを取得（型は DashboardData）
  const { data, isDemo } = await getDashboard();
  const running = data.agents.filter((a) => a.status === "running").length;
  // おすすめ＝80点以上（data.jobs は採点済みの上位3件）
  const recommended = data.jobs.filter((j) => j.score >= 80).length;

  return (
    <AppShell status={<StatusPill>{running} エージェント稼働中</StatusPill>}>
      <div className="mx-auto max-w-[1400px] space-y-6 p-4 sm:p-6">
        {isDemo && (
          <div className="flex items-center gap-2 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
            <Info className="size-3.5" />
            バックエンドに接続できないため、デモデータを表示しています
          </div>
        )}

        {/* 見出し（挨拶は時間帯で変わる。名前は profile から。無ければ省く） */}
        <FadeIn>
          <section className="flex flex-wrap items-end justify-between gap-3">
            <div className="min-w-0">
              <Greeting name={data.user.name} />
              <h1 className="mt-1 font-display text-2xl font-bold leading-tight tracking-wide [word-break:auto-phrase] sm:text-3xl">
                {recommended > 0 ? (
                  <>
                    今日は{" "}
                    <span className="bg-gradient-to-r from-primary to-cyan bg-clip-text text-transparent drop-shadow-[0_0_18px_var(--primary)]">
                      <CountUp value={`${recommended}件`} />
                    </span>{" "}
                    のおすすめ求人があります
                  </>
                ) : (
                  "求人を貼り付けて、おすすめを探しましょう"
                )}
              </h1>
            </div>
            {data.user.targetRole ? (
              <Badge tone="primary">目標: {data.user.targetRole}</Badge>
            ) : (
              <Link href="/preferences" className="text-xs text-primary underline-offset-2 hover:underline">
                希望条件を登録する
              </Link>
            )}
          </section>
        </FadeIn>

        {/* インタビューへの入口（見出しのすぐ下） */}
        <FadeIn delay={0.08}>
          <InterviewEntryCard progress={data.interview} />
        </FadeIn>

        {/* ② 部品を配列の数だけ並べる */}
        <section className="grid grid-cols-2 gap-3 sm:gap-4 xl:grid-cols-4">
          {data.metrics.map((m, i) => (
            <MetricCard key={m.label} metric={m} index={i} />
          ))}
        </section>

        {/* エージェントの流れ */}
        <FadeIn delay={0.3}>
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Workflow className="size-4 text-primary" />
                <CardTitle>エージェントパイプライン</CardTitle>
              </div>
              <CardDescription>毎朝 6:00 に自動実行</CardDescription>
            </CardHeader>
            <CardContent>
              <AgentPipeline agents={data.agents} />
            </CardContent>
          </Card>
        </FadeIn>

        <FadeIn delay={0.4}>
          <section className="grid grid-cols-[minmax(0,1fr)] gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            {/* おすすめ求人 */}
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>おすすめ求人</CardTitle>
                  <CardDescription className="mt-1">経歴DBとフィードバックから自動評価</CardDescription>
                </div>
                <Button size="sm" variant="ghost" asChild>
                  <Link href="/jobs">すべて表示</Link>
                </Button>
              </CardHeader>
              <CardContent className="space-y-3">
                {data.jobs.length === 0 ? (
                  <div className="rounded-xl border border-dashed border-border-strong p-6 text-center text-xs text-muted-foreground">
                    まだ採点した求人がありません。
                    <Link href="/jobs" className="ml-1 text-primary underline-offset-2 hover:underline">
                      求人を貼り付ける
                    </Link>
                  </div>
                ) : (
                  data.jobs.map((job) => <JobCard key={job.id} job={job} />)
                )}
              </CardContent>
            </Card>

            {/* エージェントの動き */}
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Activity className="size-4 text-primary" />
                  <CardTitle>エージェントの動き</CardTitle>
                </div>
                <Badge tone="primary">リアルタイム</Badge>
              </CardHeader>
              <CardContent>
                <ActivityFeed events={data.activity} />
              </CardContent>
            </Card>
          </section>
        </FadeIn>

        <FadeIn delay={0.5}>
          <section className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <LineChart className="size-4 text-primary" />
                  <CardTitle>マッチ精度の推移</CardTitle>
                </div>
                <CardDescription>
                  フィードバック {data.accuracy.at(-1)?.feedbackCount ?? 0} 件で学習
                </CardDescription>
              </CardHeader>
              <CardContent>
                <AccuracyChart data={data.accuracy} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Database className="size-4 text-primary" />
                  <CardTitle>経歴ファクトDB</CardTitle>
                </div>
                <Button size="sm" asChild>
                  <Link href="/interview">インタビューを開始</Link>
                </Button>
              </CardHeader>
              <CardContent>
                <FactDbCard factDb={data.factDb} />
              </CardContent>
            </Card>
          </section>
        </FadeIn>
      </div>
    </AppShell>
  );
}
