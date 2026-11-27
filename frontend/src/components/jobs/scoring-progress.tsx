"use client";

// 採点の進み具合（登録 → 照合 → 根拠の確認 → 完了）
import { Check, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export type ScoringStep = "sending" | "reading" | "checking" | "done";

const STEPS: { key: ScoringStep; label: string }[] = [
  { key: "sending", label: "求人を登録" },
  { key: "reading", label: "読んで経歴DBと照合" },
  { key: "checking", label: "理由の根拠を確認" },
  { key: "done", label: "完了" },
];

export function ScoringProgress({ step, message }: { step: ScoringStep; message?: string }) {
  const current = STEPS.findIndex((s) => s.key === step);
  return (
    <div role="status" className="rounded-xl border border-primary/30 bg-primary/[0.06] p-3">
      <ol className="flex flex-wrap items-center gap-x-4 gap-y-2">
        {STEPS.map((s, i) => {
          const done = i < current || step === "done";
          const active = i === current && step !== "done";
          return (
            <li
              key={s.key}
              className={cn(
                "flex items-center gap-1.5 text-xs",
                done ? "text-success" : active ? "text-primary" : "text-muted-foreground/60",
              )}
            >
              {done ? (
                <Check className="size-3.5" />
              ) : active ? (
                <Loader2 className="size-3.5 animate-spin" />
              ) : (
                <span className="grid size-3.5 place-items-center rounded-full border border-current text-[9px]">{i + 1}</span>
              )}
              {s.label}
            </li>
          );
        })}
      </ol>
      {message && <p className="mt-2 text-[11px] text-muted-foreground">{message}</p>}
    </div>
  );
}
