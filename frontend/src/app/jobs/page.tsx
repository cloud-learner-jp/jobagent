import { getInterviewStatus, getJobSamples, getJobs } from "@/lib/api";
import { AppShell } from "@/components/layout/app-shell";
import { StatusPill } from "@/components/layout/app-header";
import { JobsWorkspace } from "@/components/jobs/jobs-workspace";

export const metadata = { title: "求人採点 | Job Agent" };
// 毎回最新の求人を表示する（ビルド時に静的生成しない）
export const dynamic = "force-dynamic";

export default async function JobsPage() {
  const [{ data: jobs }, { data: samples }, { data: status }] = await Promise.all([
    getJobs(),
    getJobSamples(),
    getInterviewStatus(), // LLM の接続先はエージェント共通
  ]);

  return (
    <AppShell status={<StatusPill>マッチング担当 待機中</StatusPill>}>
      <JobsWorkspace initialJobs={jobs} samples={samples} provider={status.provider} />
    </AppShell>
  );
}
