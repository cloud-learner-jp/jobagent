import { CheckCircle2, Lightbulb, HelpCircle } from "lucide-react";
import type { Confidence } from "@/lib/types";
import { cn } from "@/lib/utils";

// 確からしさラベル ✅確定 / 🔵想起 / 🟡推定 を、どの画面でも同じ見た目で出す部品
const CONF = {
  confirmed: { label: "確定", icon: CheckCircle2, cls: "border-success/30 bg-success/10 text-success" },
  recalled: { label: "想起", icon: Lightbulb, cls: "border-primary/30 bg-primary/10 text-primary" },
  estimated: { label: "推定", icon: HelpCircle, cls: "border-warning/30 bg-warning/10 text-warning" },
} satisfies Record<Confidence, { label: string; icon: unknown; cls: string }>;
// satisfies：「この形を満たしているか」だけチェックし、具体的な型はそのまま残す

export function ConfidenceBadge({
  value,
  compact = false,
  className,
}: {
  value: Confidence | null | undefined;
  compact?: boolean;
  className?: string;
}) {
  if (!value) return null;
  const c = CONF[value];
  return (
    <span
      title={value === "estimated" ? "推定：書類には使いません" : undefined}
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] font-medium leading-none",
        c.cls,
        className,
      )}
    >
      <c.icon className="size-3" />
      {!compact && c.label}
    </span>
  );
}
