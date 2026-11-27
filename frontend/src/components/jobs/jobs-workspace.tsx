"use client";

/**
 * 求人採点（/jobs）
 * ------------------------------------------------------------
 * 1. 求人の本文を貼り付けて「採点する」
 * 2. ③マッチング担当が、経歴DBの「使ってよい事実」と照らし合わせて 0〜100点で採点（進み具合を SSE で表示）
 * 3. 一覧で、合う理由（根拠付き）・足りない点・👍👎・状態を管理する
 *
 * 求人の収集（アラートメールなど）はフェーズ4。今は手動の貼り付けだけ（求人サイトのスクレイピングはしない）。
 */
import { useRef, useState } from "react";
import { ClipboardPaste, Cpu, FlaskConical, Sparkles } from "lucide-react";
import type { JobEvent, JobItem, JobSample, JobStatus, LlmProvider } from "@/lib/types";
import { fetchJobs, postJobFeedback, postJobStatus, streamCreateJob, streamRescoreJob } from "@/lib/client-api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { JobDetailCard } from "./job-detail-card";
import { ScoringProgress, type ScoringStep } from "./scoring-progress";

type Props = { initialJobs: JobItem[]; samples: JobSample[]; provider: LlmProvider };

// 一覧の並び：点数の高い順（未採点は最後）、同点なら ID の新しい順（バックエンドと同じ）
function sortJobs(list: JobItem[]): JobItem[] {
  return [...list].sort((a, b) => (b.scored ? b.score : -1) - (a.scored ? a.score : -1) || b.id.localeCompare(a.id));
}

export function JobsWorkspace({ initialJobs, samples, provider }: Props) {
  const [jobs, setJobs] = useState<JobItem[]>(initialJobs);
  const [text, setText] = useState("");
  const [progress, setProgress] = useState<{ step: ScoringStep; message?: string; jobId?: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const busy = progress !== null && progress.step !== "done";
  // 今回の採点で、結果（job イベント）やエラーが届いたか
  const outcome = useRef<"none" | "job" | "error">("none");
  // 関数で読む：await の間に handle が書き換えるが、TypeScript は直前の代入（"none"）のままだと思い込むため
  const readOutcome = () => outcome.current;

  // 1件を差し替える（無ければ足す）
  const upsert = (job: JobItem) =>
    setJobs((prev) => sortJobs([job, ...prev.filter((j) => j.id !== job.id)]));

  // SSE のイベントを画面の状態に反映する（新規登録・採点し直しで共通）
  const handle = (ev: JobEvent) => {
    switch (ev.type) {
      case "created":
        setProgress((p) => ({ ...p, step: "reading", jobId: ev.jobId }));
        return;
      case "status":
        setProgress((p) => ({ ...p, step: ev.step, message: ev.message }));
        return;
      case "job":
        outcome.current = "job";
        upsert(ev.job);
        setProgress((p) => ({ ...p, step: "done", message: `${ev.job.id} を ${ev.job.score}点 と採点しました` }));
        return;
      case "error":
        outcome.current = "error";
        setError(ev.message);
        return;
    }
  };

  const run = async (start: () => Promise<void>) => {
    setError(null);
    outcome.current = "none";
    try {
      await start();
      if (readOutcome() === "none") {
        // 接続が途中で切れた等。採点はバックエンドで続いていることがあるので、そう伝える
        setError("採点の結果を受け取れませんでした。採点が続いている場合があるので、少し待ってからページを再読み込みしてください");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      // 結果が届かなかったときは一覧を読み直す（登録だけされた求人も「未採点」として出す）
      if (readOutcome() !== "job") {
        fetchJobs().then((list) => setJobs(sortJobs(list))).catch(() => {});
      }
      // 失敗したときは進み具合を消す（成功時は「完了」を残す）
      setProgress((p) => (p && p.step === "done" ? p : null));
    }
  };

  const submit = () => {
    const raw = text.trim();
    if (raw.length < 20 || busy) return;
    setProgress({ step: "sending" });
    void run(async () => {
      await streamCreateJob(raw, handle);
      setText("");
    });
  };

  const rescore = (id: string) => {
    setProgress({ step: "reading", jobId: id });
    void run(() => streamRescoreJob(id, handle));
  };

  const feedback = async (id: string, rating: "up" | "down", reason?: string) => {
    try {
      upsert(await postJobFeedback(id, rating, reason));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  const changeStatus = async (id: string, status: JobStatus) => {
    try {
      const job = await postJobStatus(id, status);
      if (status === "archived") setJobs((prev) => prev.filter((j) => j.id !== id));
      else upsert(job);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-4 sm:p-6">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold">求人採点</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            ③マッチング担当が、経歴DBの「書類に使える事実」だけを根拠に採点します（推定の事実は根拠にしません）
          </p>
        </div>
        {provider === "demo" ? (
          <span className="inline-flex items-center gap-1 rounded-md border border-warning/30 bg-warning/10 px-2 py-1 text-[11px] text-warning">
            <FlaskConical className="size-3" />
            デモモード（キーワード照合で採点）
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-md border border-success/30 bg-success/10 px-2 py-1 text-[11px] text-success">
            <Cpu className="size-3" />
            {provider === "bedrock" ? "Bedrock" : "Claude API"}（1件につき1回呼び出し）
          </span>
        )}
      </header>

      {/* 貼り付けフォーム */}
      <Card>
        <CardHeader>
          <div>
            <div className="flex items-center gap-2">
              <ClipboardPaste className="size-4 text-primary" />
              <CardTitle>求人を貼り付けて採点</CardTitle>
            </div>
            <CardDescription className="mt-1">
              求人サイトやアラートメールの本文を、そのまま貼り付けてください（職種・会社・勤務地・年収・必須/歓迎の条件などが入っていると精度が上がります）
            </CardDescription>
          </div>
        </CardHeader>
        <CardContent className="space-y-3">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={8}
            maxLength={20000}
            disabled={busy}
            placeholder={"【職種名】会社名\n勤務地：…\n年収：…\n\n■必須\n・…\n■歓迎\n・…"}
            className="w-full resize-y rounded-xl border border-border-strong bg-card/60 p-3 text-sm outline-none placeholder:text-muted-foreground/60 focus:border-primary/50"
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            {/* デモモードでは、架空の求人サンプルをワンクリックで入れられる（本物の Claude では料金がかかるので出さない） */}
            {provider === "demo" && samples.length > 0 ? (
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="text-[11px] text-muted-foreground">サンプル（架空）：</span>
                {samples.map((s) => (
                  <Button key={s.label} size="sm" variant="ghost" disabled={busy} onClick={() => setText(s.text)}>
                    {s.label}
                  </Button>
                ))}
              </div>
            ) : (
              <span className="text-[11px] text-muted-foreground">{text.trim().length} 文字</span>
            )}
            <Button variant="primary" onClick={submit} disabled={busy || text.trim().length < 20}>
              <Sparkles />
              採点する
            </Button>
          </div>
          {progress && <ScoringProgress step={progress.step} message={progress.message} />}
          {error && (
            <p role="alert" className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
              {error}
            </p>
          )}
        </CardContent>
      </Card>

      {/* 一覧 */}
      <section className="space-y-3">
        <h2 className="text-sm font-medium text-muted-foreground">
          登録した求人（{jobs.length}件・点数の高い順）
        </h2>
        {jobs.length === 0 ? (
          <p className="rounded-xl border border-dashed border-border-strong p-8 text-center text-xs text-muted-foreground">
            まだ求人がありません。上のフォームに求人の本文を貼り付けてください。
          </p>
        ) : (
          jobs.map((job) => (
            <JobDetailCard
              key={job.id}
              job={job}
              busy={busy}
              onRescore={rescore}
              onFeedback={feedback}
              onStatus={changeStatus}
            />
          ))
        )}
      </section>
    </div>
  );
}
