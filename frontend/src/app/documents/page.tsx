import { getDocuments, getInterviewStatus, getJobs, getPreferences } from "@/lib/api";
import type { DocKind } from "@/lib/types";
import { DOC_KINDS } from "@/lib/documents";
import { AppShell } from "@/components/layout/app-shell";
import { StatusPill } from "@/components/layout/app-header";
import { DocumentsWorkspace } from "@/components/documents/documents-workspace";

export const metadata = { title: "応募書類 | Job Agent" };
export const dynamic = "force-dynamic";

// 【TypeScript基本】Next.js 15 では、URL の ?jobId=... は Promise で渡ってくるので await して読む
type SearchParams = Promise<{ jobId?: string; kind?: string }>;

export default async function DocumentsPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  const [{ data: docs }, { data: jobs }, { data: prefs }, { data: status }] = await Promise.all([
    getDocuments(),
    getJobs(),
    getPreferences(),
    getInterviewStatus(),
  ]);
  // URL の値は信用せず、決まった種類・実在する求人だけを使う
  const kind: DocKind = params.kind && params.kind in DOC_KINDS ? (params.kind as DocKind) : "resume_apply";
  const jobId = jobs.some((j) => j.id === params.jobId) ? params.jobId! : null;

  return (
    <AppShell status={<StatusPill>書類作成 待機中</StatusPill>}>
      {/* key：求人カードから別の求人で開き直したとき、フォームの初期値を入れ直す */}
      <DocumentsWorkspace
        key={`${kind}-${jobId}`}
        initialDocuments={docs}
        jobs={jobs}
        desiredRoles={prefs.desiredRoles}
        provider={status.provider}
        initialKind={kind}
        initialJobId={jobId}
      />
    </AppShell>
  );
}
