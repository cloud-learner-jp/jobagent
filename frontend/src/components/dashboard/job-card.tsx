"use client"; // ボタンのクリックなど「動き」があるコンポーネントに付ける

/**
 * 【TypeScript基本②の応用：状態(state)を持つコンポーネント】
 * useState で「押された👍👎」を覚えておき、変わると画面が自動で更新される。
 */
import { useState } from "react";
import Link from "next/link";
import { ThumbsUp, ThumbsDown, Wand2, MapPin, Wallet, Laptop, CheckCircle2, AlertCircle } from "lucide-react";
import type { JobPosting } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ScoreRing } from "./score-ring";
import { cn } from "@/lib/utils";
import { JOB_STATUS_LABEL } from "@/lib/job-status";
import { postJobFeedback } from "@/lib/client-api";

type Feedback = "up" | "down" | null;

export function JobCard({ job }: { job: JobPosting }) {
  // useState<型>(初期値) … [今の値, 値を変える関数] の組が返る
  const [feedback, setFeedback] = useState<Feedback>(null);
  const status = JOB_STATUS_LABEL[job.status];

  // 👍👎 を job_feedback テーブルに保存する（理由は /jobs 画面で書ける）。
  // 取り消し（もう一度押す）は画面の表示だけ戻す。保存に失敗しても画面は動く（デモデータのときなど）
  const rate = (r: "up" | "down") => {
    const next = feedback === r ? null : r;
    setFeedback(next);
    if (next) postJobFeedback(job.id, next).catch((e) => console.warn("[job-card] 👍👎を保存できませんでした:", e));
  };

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
                onClick={() => rate("up")}
                className={cn(feedback === "up" && "bg-success/15 text-success hover:text-success")}
              >
                <ThumbsUp />
              </Button>
              <Button
                size="icon"
                variant="ghost"
                aria-label="合わない求人"
                onClick={() => rate("down")}
                className={cn(feedback === "down" && "bg-danger/15 text-danger hover:text-danger")}
              >
                <ThumbsDown />
              </Button>
              {/* 【TypeScript基本】asChild：Button の見た目のまま、中身の Link（ページ移動）として動かす */}
              <Button size="sm" variant="primary" asChild>
                <Link href={`/documents?jobId=${encodeURIComponent(job.id)}&kind=pr_motivation`}>
                  <Wand2 />
                  書類を作成
                </Link>
              </Button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
