"use client";

/**
 * 求人1件のカード（/jobs）
 * - 合う理由には、根拠にした経歴の事実（参照ID）をチップで出す。根拠の無い理由は保存されない
 * - ギャップは種類（経験なし / 学習で補える / 曖昧）を色で分ける
 * - 👍👎 は理由も一緒に保存できる（⑦改善担当の学習材料・次の採点のヒントになる）
 */
import { useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  Archive,
  BookOpen,
  CheckCircle2,
  HelpCircle,
  Laptop,
  MapPin,
  RefreshCw,
  ShieldCheck,
  ThumbsDown,
  ThumbsUp,
  Wallet,
  Wand2,
} from "lucide-react";
import type { FactRef, GapKind, JobItem, JobPosting } from "@/lib/types";
import { JOB_STATUSES, JOB_STATUS_LABEL } from "@/lib/job-status";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScoreRing } from "@/components/dashboard/score-ring";
import { cn } from "@/lib/utils";

const GAP_LABEL: Record<GapKind, { text: string; icon: typeof AlertCircle; className: string }> = {
  missing: { text: "経験なし", icon: AlertCircle, className: "text-danger" },
  learning: { text: "学習で補える", icon: BookOpen, className: "text-primary" },
  vague: { text: "曖昧（推定のみ）", icon: HelpCircle, className: "text-warning" },
};

function FactChip({ fact }: { fact: FactRef }) {
  return (
    <span
      title={fact.ref}
      className={cn(
        "inline-flex max-w-full items-center gap-1 truncate rounded-md border px-1.5 py-0.5 text-[10px]",
        fact.kind === "usable" && "border-success/30 bg-success/10 text-success",
        fact.kind === "learning" && "border-primary/30 bg-primary/10 text-primary",
        fact.kind === "vague" && "border-warning/30 bg-warning/10 text-warning",
      )}
    >
      {fact.kind === "learning" ? "学習" : fact.kind === "vague" ? "推定" : "経歴"}：{fact.label}
    </span>
  );
}

type Props = {
  job: JobItem;
  busy: boolean; // ほかの求人を採点中など、操作できないとき
  onRescore: (id: string) => void;
  onFeedback: (id: string, rating: "up" | "down", reason?: string) => Promise<void>;
  onStatus: (id: string, status: JobPosting["status"] | "archived") => Promise<void>;
};

export function JobDetailCard({ job, busy, onRescore, onFeedback, onStatus }: Props) {
  // 👍👎 を押したら、理由を書ける欄を開く（書かずに閉じてもよい）
  const [pending, setPending] = useState<"up" | "down" | null>(null);
  const [reason, setReason] = useState("");
  const [saving, setSaving] = useState(false);
  const rating = job.feedback?.rating ?? null;

  const submitFeedback = async (r: "up" | "down", text?: string) => {
    setSaving(true);
    try {
      await onFeedback(job.id, r, text);
      setPending(null);
      setReason("");
    } finally {
      setSaving(false);
    }
  };

  return (
    <article className="ui-card rounded-xl border border-border bg-card/70 p-4">
      <div className="flex items-start gap-4">
        {job.scored ? (
          <ScoreRing score={job.score} size={56} />
        ) : (
          <div className="grid size-14 shrink-0 place-items-center rounded-full border border-dashed border-border-strong text-[10px] text-muted-foreground">
            未採点
          </div>
        )}

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-sm font-semibold">{job.title}</h3>
            <Badge tone={JOB_STATUS_LABEL[job.status].tone}>{JOB_STATUS_LABEL[job.status].text}</Badge>
            <span className="font-mono text-[10px] text-muted-foreground">{job.id}</span>
          </div>
          <p className="mt-0.5 text-xs text-muted-foreground">{job.company}</p>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
            <span className="inline-flex items-center gap-1"><MapPin className="size-3" />{job.location}</span>
            <span className="inline-flex items-center gap-1"><Laptop className="size-3" />{job.workStyle}</span>
            <span className="inline-flex items-center gap-1"><Wallet className="size-3" />{job.salary}</span>
          </div>
          {job.matchSummary && <p className="mt-2 text-xs font-medium text-foreground/90">{job.matchSummary}</p>}
        </div>
      </div>

      {/* 合う理由（根拠付き） */}
      {job.reasonDetails.length > 0 && (
        <section className="mt-4">
          <h4 className="mb-1.5 text-[11px] font-medium text-muted-foreground">合う理由（根拠は経歴DBの事実）</h4>
          <ul className="space-y-2">
            {job.reasonDetails.map((r, i) => (
              <li key={i} className="text-xs">
                <div className="flex items-start gap-1.5">
                  <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-success" />
                  <span>{r.text}</span>
                </div>
                <div className="mt-1 flex flex-wrap gap-1 pl-5">
                  {r.facts.map((f) => <FactChip key={f.ref} fact={f} />)}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* 足りない点 */}
      {job.gapDetails.length > 0 && (
        <section className="mt-4">
          <h4 className="mb-1.5 text-[11px] font-medium text-muted-foreground">足りない点</h4>
          <ul className="space-y-2">
            {job.gapDetails.map((g, i) => {
              const label = GAP_LABEL[g.kind];
              const Icon = label.icon;
              return (
                <li key={i} className="text-xs">
                  <div className="flex items-start gap-1.5">
                    <Icon className={cn("mt-0.5 size-3.5 shrink-0", label.className)} />
                    <span className="text-foreground/85">{g.text}</span>
                    <span className={cn("ml-auto shrink-0 text-[10px]", label.className)}>{label.text}</span>
                  </div>
                  {g.facts.length > 0 && (
                    <div className="mt-1 flex flex-wrap gap-1 pl-5">
                      {g.facts.map((f) => <FactChip key={f.ref} fact={f} />)}
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {/* 根拠の無い理由を捨てたことも隠さず出す */}
      {job.droppedReasons > 0 && (
        <p className="mt-3 inline-flex items-center gap-1 text-[11px] text-muted-foreground">
          <ShieldCheck className="size-3.5 text-success" />
          経歴DBに根拠の無い理由を {job.droppedReasons} 件、除外しました
        </p>
      )}

      {/* 操作 */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <label className="sr-only" htmlFor={`status-${job.id}`}>状態</label>
          <select
            id={`status-${job.id}`}
            value={job.status}
            disabled={busy}
            onChange={(e) => onStatus(job.id, e.target.value as JobPosting["status"])}
            className="h-7 rounded-lg border border-border-strong bg-card px-2 text-xs"
          >
            {JOB_STATUSES.map((s) => (
              <option key={s} value={s}>{JOB_STATUS_LABEL[s].text}</option>
            ))}
          </select>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => onRescore(job.id)}>
            <RefreshCw />
            採点し直す
          </Button>
          <Button size="sm" variant="primary" asChild>
            <Link href={`/documents?jobId=${encodeURIComponent(job.id)}&kind=pr_motivation`}>
              <Wand2 />
              書類を作成
            </Link>
          </Button>
          <Button size="sm" variant="ghost" disabled={busy} onClick={() => onStatus(job.id, "archived")} aria-label="一覧から外す">
            <Archive />
            <span className="hidden sm:inline">外す</span>
          </Button>
        </div>
        <div className="flex items-center gap-1">
          <Button
            size="icon"
            variant="ghost"
            aria-label="良い求人"
            aria-pressed={rating === "up"}
            disabled={saving}
            onClick={() => setPending(pending === "up" ? null : "up")}
            className={cn(rating === "up" && "bg-success/15 text-success hover:text-success")}
          >
            <ThumbsUp />
          </Button>
          <Button
            size="icon"
            variant="ghost"
            aria-label="合わない求人"
            aria-pressed={rating === "down"}
            disabled={saving}
            onClick={() => setPending(pending === "down" ? null : "down")}
            className={cn(rating === "down" && "bg-danger/15 text-danger hover:text-danger")}
          >
            <ThumbsDown />
          </Button>
        </div>
      </div>

      {/* 👍👎 の理由（任意） */}
      {pending && (
        <form
          className="mt-3 flex flex-wrap items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void submitFeedback(pending, reason);
          }}
        >
          <input
            autoFocus
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            maxLength={500}
            placeholder={pending === "up" ? "良いと思った理由（任意）" : "合わない理由（任意。例：出社が多い）"}
            className="h-8 min-w-0 flex-1 rounded-lg border border-border-strong bg-card px-3 text-xs outline-none focus:border-primary/50"
          />
          <Button type="submit" size="sm" variant="primary" disabled={saving}>
            {pending === "up" ? "👍" : "👎"} を保存
          </Button>
        </form>
      )}
      {job.feedback?.reason && !pending && (
        <p className="mt-2 text-[11px] text-muted-foreground">
          {job.feedback.rating === "up" ? "👍" : "👎"} の理由：{job.feedback.reason}
        </p>
      )}
    </article>
  );
}
