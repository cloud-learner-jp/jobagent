"use client"; // ボタンのクリックなど「動き」があるコンポーネントに付ける

/**
 * 【TypeScript基本②の応用：状態(state)を持つコンポーネント】
 * useState で「押された👍👎」を覚えておき、変わると画面が自動で更新される。
 */
import { useState } from "react";
import { ThumbsUp, ThumbsDown, Wand2, MapPin, Wallet, Laptop, CheckCircle2, AlertCircle } from "lucide-react";
import type { JobPosting } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScoreRing } from "./score-ring";
import { cn } from "@/lib/utils";

type Feedback = "up" | "down" | null;

const STATUS_LABEL: Record<JobPosting["status"], { text: string; tone: "primary" | "warning" | "neutral" | "success" }> = {
  new: { text: "新着", tone: "primary" },
  reviewing: { text: "検討中", tone: "neutral" },
  drafting: { text: "書類作成中", tone: "warning" },
  applied: { text: "応募済み", tone: "success" },
};

export function JobCard({ job }: { job: JobPosting }) {
  // useState<型>(初期値) … [今の値, 値を変える関数] の組が返る
  const [feedback, setFeedback] = useState<Feedback>(null);
  const status = STATUS_LABEL[job.status];

  return (
    <div className="group rounded-xl border border-border bg-white/[0.015] p-4 transition-colors hover:border-border-strong hover:bg-white/[0.03]">
      <div className="flex items-start gap-4">
        <ScoreRing score={job.score} />

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="truncate text-sm font-medium">{job.title}</h4>
            <Badge tone={status.tone}>{status.text}</Badge>
          </div>
          <p className="mt-0.5 text-xs text-muted-foreground">{job.company}</p>

          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-muted-foreground">
            <span className="inline-flex items-center gap-1"><MapPin className="size-3" />{job.location}</span>
            <span className="inline-flex items-center gap-1"><Laptop className="size-3" />{job.workStyle}</span>
            <span className="inline-flex items-center gap-1"><Wallet className="size-3" />{job.salary}</span>
          </div>

          {/* 配列.map() で、配列の要素を1つずつ画面の部品に変換する */}
          <ul className="mt-3 space-y-1">
            {job.reasons.map((r) => (
              <li key={r} className="flex items-start gap-1.5 text-xs text-foreground/85">
                <CheckCircle2 className="mt-0.5 size-3.5 shrink-0 text-success" />
                {r}
              </li>
            ))}
            {job.gaps.map((g) => (
              <li key={g} className="flex items-start gap-1.5 text-xs text-muted-foreground">
                <AlertCircle className="mt-0.5 size-3.5 shrink-0 text-warning" />
                {g}
              </li>
            ))}
          </ul>

          <div className="mt-3 flex items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1">
              {job.tags.map((t) => (
                <Badge key={t}>{t}</Badge>
              ))}
            </div>
            <div className="flex items-center gap-1">
              <Button
                size="icon"
                variant="ghost"
                aria-label="良い求人"
                onClick={() => setFeedback(feedback === "up" ? null : "up")}
                className={cn(feedback === "up" && "bg-success/15 text-success hover:text-success")}
              >
                <ThumbsUp />
              </Button>
              <Button
                size="icon"
                variant="ghost"
                aria-label="合わない求人"
                onClick={() => setFeedback(feedback === "down" ? null : "down")}
                className={cn(feedback === "down" && "bg-danger/15 text-danger hover:text-danger")}
              >
                <ThumbsDown />
              </Button>
              <Button size="sm" variant="primary">
                <Wand2 />
                書類を作成
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
