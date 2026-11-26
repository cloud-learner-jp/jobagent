import { getFactProjects, getInterviewStatus } from "@/lib/api";
import { Sidebar } from "@/components/dashboard/sidebar";
import { AppHeader, StatusPill } from "@/components/app-header";
import { InterviewWorkspace } from "@/components/interview/interview-workspace";

export const metadata = { title: "経歴インタビュー | Job Agent" };
// 毎回最新の経歴DBを表示する（ビルド時に静的生成しない）
export const dynamic = "force-dynamic";

export default async function InterviewPage() {
  // サーバー側で最初の表示に必要なデータを取ってから、画面（client）に渡す
  const [{ data: projects }, { data: status }] = await Promise.all([
    getFactProjects(),
    getInterviewStatus(),
  ]);

  return (
    <div className="bg-grid flex min-h-screen">
      <Sidebar />
      <main className="min-w-0 flex-1">
        <AppHeader initial="山" status={<StatusPill>インタビュー担当 稼働中</StatusPill>} />
        <InterviewWorkspace initialProjects={projects} provider={status.provider} />
      </main>
    </div>
  );
}
