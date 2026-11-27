"use client";

/**
 * 応募書類（/documents）
 * ------------------------------------------------------------
 * 左：作成フォームと、作った書類の一覧
 * 右：作成中は掛け合いのタイムライン（SSE で届くたびに足していく）、仕上がったら書類
 *
 * 掛け合いはバックエンドで最後まで動く（画面を離れても保存される）。
 * 途中で接続が切れたら、一覧を読み直して知らせる。
 */
import { useRef, useState } from "react";
import { Cpu, FileText, FlaskConical } from "lucide-react";
import type { CompanyInfo, CreateDocumentInput, DocKind, DocumentEvent, DocumentItem, JobItem, LlmProvider } from "@/lib/types";
import { DOC_KINDS } from "@/lib/documents";
import { pickLine } from "@/lib/reactions";
import { fetchDocuments, streamCreateDocument } from "@/lib/client-api";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { DocumentForm } from "./document-form";
import { DebateTimeline, type Current, type RoundView } from "./debate-timeline";
import { DocumentView } from "./document-view";

type Props = {
  initialDocuments: DocumentItem[];
  jobs: JobItem[];
  desiredRoles: string[];
  provider: LlmProvider;
  initialKind: DocKind;
  initialJobId: string | null;
};

type Run = {
  rounds: RoundView[];
  current: Current;
  company: CompanyInfo | null;
  notices: string[];
  lines: Record<number, string>; // 往復ごとの差し戻しのセリフ（描き直すたびに変わらないよう覚えておく）
};

const EMPTY_RUN: Run = { rounds: [], current: null, company: null, notices: [], lines: {} };

export function DocumentsWorkspace({ initialDocuments, jobs, desiredRoles, provider, initialKind, initialJobId }: Props) {
  const [docs, setDocs] = useState<DocumentItem[]>(initialDocuments);
  const [selectedId, setSelectedId] = useState<string | null>(initialDocuments[0]?.id ?? null);
  const [run, setRun] = useState<Run | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const finished = useRef(false); // 仕上がり（document）かエラーが届いたか
  const rightRef = useRef<HTMLDivElement>(null); // 右側（掛け合い・書類）の場所
  const readFinished = () => finished.current; // await の後で読むため関数にする（jobs-workspace と同じ理由）

  // 狭い画面（1列の表示）では、掛け合い・書類がフォームと一覧の下に来るので、そこまでスクロールする
  const revealRight = () => {
    if (window.matchMedia("(max-width: 1023px)").matches) {
      requestAnimationFrame(() => rightRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
    }
  };

  // 往復 n の情報を書き換える（無ければ足す）
  // 【TypeScript基本】Partial<T>：T の項目を全部「あってもなくてもよい」にした型
  const patchRound = (round: number, patch: Partial<RoundView>) =>
    setRun((r) => {
      if (!r) return r;
      const exists = r.rounds.some((x) => x.round === round);
      const rounds = exists
        ? r.rounds.map((x) => (x.round === round ? { ...x, ...patch } : x))
        : [...r.rounds, { round, ...patch }];
      return { ...r, rounds };
    });

  const handle = (ev: DocumentEvent) => {
    switch (ev.type) {
      case "status":
        setRun((r) => r && { ...r, current: { agent: ev.agent, round: ev.round, message: ev.message } });
        return;
      case "company":
        setRun((r) => r && { ...r, company: ev.company });
        return;
      case "notice":
        setRun((r) => r && { ...r, notices: [...r.notices, ev.message] });
        return;
      case "draft":
        patchRound(ev.round, { draft: ev.sections });
        return;
      case "check":
        if (ev.rejected > 0) {
          setRun((r) => r && { ...r, lines: { ...r.lines, [ev.round]: pickLine("rejected", Date.now()) } });
        }
        patchRound(ev.round, { check: { rejected: ev.rejected, checks: ev.checks } });
        return;
      case "review":
        patchRound(ev.round, { review: { satisfied: ev.satisfied, verdictLine: ev.verdictLine, comments: ev.comments } });
        return;
      case "document":
        finished.current = true;
        setDocs((prev) => [ev.document, ...prev.filter((d) => d.id !== ev.document.id)]);
        setSelectedId(ev.document.id);
        setRun((r) => r && { ...r, current: null });
        return;
      case "error":
        finished.current = true;
        setError(ev.message);
        setRun((r) => r && { ...r, current: null });
        return;
    }
  };

  const create = async (input: CreateDocumentInput) => {
    setError(null);
    setBusy(true);
    finished.current = false;
    setRun({ ...EMPTY_RUN });
    setSelectedId(null);
    revealRight();
    try {
      await streamCreateDocument(input, handle);
      if (!readFinished()) {
        setError("書類の結果を受け取れませんでした。作成が続いている場合があるので、少し待ってから再読み込みしてください");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setRun(null); // 始まる前に断られた（求人サイトの URL など）ときは、タイムラインを出さない
    } finally {
      setBusy(false);
      if (!readFinished()) fetchDocuments().then(setDocs).catch(() => {});
    }
  };

  const selected = docs.find((d) => d.id === selectedId) ?? null;

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-4 sm:p-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">応募書類</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            ④書類作成・⑤事実確認・⑤&apos;採用担当役の掛け合いで作ります。根拠の無い文・言い過ぎの文は仕上がりに残りません
          </p>
        </div>
        {provider === "demo" ? (
          <span className="inline-flex items-center gap-1 rounded-md border border-warning/30 bg-warning/10 px-2 py-1 text-[11px] text-warning">
            <FlaskConical className="size-3" />
            デモモード（台本の掛け合い）
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-md border border-success/30 bg-success/10 px-2 py-1 text-[11px] text-success">
            <Cpu className="size-3" />
            {provider === "bedrock" ? "Bedrock" : "Claude API"}
          </span>
        )}
      </header>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,340px)_minmax(0,1fr)]">
        <div className="space-y-6">
          <DocumentForm
            jobs={jobs}
            desiredRoles={desiredRoles}
            provider={provider}
            busy={busy}
            initialKind={initialKind}
            initialJobId={initialJobId}
            onSubmit={create}
          />
          <DocumentList docs={docs} selectedId={selectedId} onSelect={(id) => { setSelectedId(id); setRun(null); revealRight(); }} />
        </div>

        {/* 作成中は高さを確保する（狭い画面で、ここまでスクロールできるように） */}
        <div ref={rightRef} className={cn("min-w-0 scroll-mt-4 space-y-6", run && "min-h-[85vh] lg:min-h-0")}>
          {error && (
            <p role="alert" className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
              {error}
            </p>
          )}
          {run && (
            <DebateTimeline
              rounds={run.rounds}
              current={run.current}
              company={run.company}
              notices={run.notices}
              rejectedLine={(n) => run.lines[n] ?? "根拠が、ない。"}
            />
          )}
          {selected ? (
            <DocumentView key={selected.id} doc={selected} />
          ) : (
            !run && (
              <p className="rounded-xl border border-dashed border-border-strong p-10 text-center text-xs text-muted-foreground">
                左のフォームから書類を作ってください。掛け合いの様子がここに表示されます
              </p>
            )
          )}
        </div>
      </div>
    </div>
  );
}

function DocumentList({
  docs, selectedId, onSelect,
}: { docs: DocumentItem[]; selectedId: string | null; onSelect: (id: string) => void }) {
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center gap-2">
          <FileText className="size-4 text-primary" />
          <CardTitle>作った書類（{docs.length}件）</CardTitle>
        </div>
      </CardHeader>
      <CardContent>
        {docs.length === 0 ? (
          <p className="text-xs text-muted-foreground">まだありません</p>
        ) : (
          <ul className="space-y-1">
            {docs.map((d) => (
              <li key={d.id}>
                <button
                  type="button"
                  onClick={() => onSelect(d.id)}
                  className={cn(
                    "flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-xs transition-colors",
                    d.id === selectedId ? "bg-primary/10 text-foreground" : "text-muted-foreground hover:bg-white/[0.04]",
                  )}
                >
                  <span className="font-mono text-[10px]">{d.id}</span>
                  <span className="min-w-0 flex-1 truncate">
                    {DOC_KINDS[d.kind].label}
                    {d.jobId && <span className="text-muted-foreground">（{d.jobId}）</span>}
                  </span>
                  {d.status === "done" ? (
                    <span className="text-[10px]">{d.createdAt ? new Date(d.createdAt).toLocaleDateString("ja-JP") : ""}</span>
                  ) : (
                    <Badge tone={d.status === "failed" ? "danger" : "warning"}>{d.status === "failed" ? "失敗" : "作成中"}</Badge>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
