import { getLearnings } from "@/lib/api";
import { AppShell } from "@/components/layout/app-shell";
import { StatusPill } from "@/components/layout/app-header";
import { LearningWorkspace } from "@/components/learning/learning-workspace";

export const metadata = { title: "学習 | Job Agent" };
export const dynamic = "force-dynamic";

export default async function LearningPage() {
  const { data, ok } = await getLearnings();
  return (
    <AppShell status={<StatusPill>学習</StatusPill>}>
      <div className="mx-auto max-w-3xl space-y-6 p-4 sm:p-6">
        <header>
          <h1 className="font-display text-2xl font-bold">自己学習</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            個人で学んだこと・作ったものを登録します。実務経験とは分けて、応募書類の「自己研鑽」の欄に使います
          </p>
        </header>
        <LearningWorkspace initial={data} connected={ok} />
      </div>
    </AppShell>
  );
}
