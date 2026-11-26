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
import { Sidebar } from "@/components/dashboard/sidebar";
import { MetricCard } from "@/components/dashboard/metric-card";
import { JobCard } from "@/components/dashboard/job-card";
import { AgentPipeline } from "@/components/dashboard/agent-pipeline";
import { ActivityFeed } from "@/components/dashboard/activity-feed";
import { AccuracyChart } from "@/components/dashboard/accuracy-chart";
import { FactDbCard } from "@/components/dashboard/fact-db-card";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { AppHeader, StatusPill } from "@/components/app-header";

export const dynamic = "force-dynamic";

export default async function DashboardPage() {
  // ③ fetch：APIからデータを取得（型は DashboardData）
  const { data, isDemo } = await getDashboard();
  const running = data.agents.filter((a) => a.status === "running").length;

  return (
    <div className="bg-grid flex min-h-screen">
      <Sidebar />

      <main className="min-w-0 flex-1">
        <AppHeader
          initial={data.user.name.slice(0, 1)}
          status={<StatusPill>{running} エージェント稼働中</StatusPill>}
        />

        <div className="mx-auto max-w-[1400px] space-y-6 p-6">
          {isDemo && (
            <div className="flex items-center gap-2 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
              <Info className="size-3.5" />
              バックエンドに接続できないため、デモデータを表示しています
            </div>
          )}

          {/* 見出し */}
          <section className="flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-xs text-muted-foreground">おはようございます、{data.user.name}さん</p>
              <h1 className="mt-1 text-2xl font-semibold tracking-tight">
                今日は <span className="bg-gradient-to-r from-primary to-cyan bg-clip-text text-transparent">3件</span> のおすすめ求人があります
              </h1>
            </div>
            <Badge tone="primary">目標: {data.user.targetRole}</Badge>
          </section>

          {/* ② 部品を配列の数だけ並べる */}
          <section className="grid grid-cols-2 gap-4 xl:grid-cols-4">
            {data.metrics.map((m, i) => (
              <MetricCard key={m.label} metric={m} index={i} />
            ))}
          </section>

          {/* エージェントの流れ */}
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

          <section className="grid gap-6 xl:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
            {/* おすすめ求人 */}
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>おすすめ求人</CardTitle>
                  <CardDescription className="mt-1">経歴DBとフィードバックから自動評価</CardDescription>
                </div>
                <Button size="sm" variant="ghost">すべて表示</Button>
              </CardHeader>
              <CardContent className="space-y-3">
                {data.jobs.map((job) => (
                  <JobCard key={job.id} job={job} />
                ))}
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

          <section className="grid gap-6 lg:grid-cols-2">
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
        </div>
      </main>
    </div>
  );
}
