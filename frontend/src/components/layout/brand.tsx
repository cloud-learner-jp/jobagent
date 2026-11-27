import Link from "next/link";
import { Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

// 左上のロゴ。compact のときは説明文を省く（スマホのヘッダー用）
export function Brand({ className, compact = false }: { className?: string; compact?: boolean }) {
  return (
    <Link href="/" className={cn("flex items-center gap-2.5", className)}>
      <div className="grid size-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-primary to-cyan text-primary-foreground shadow-[0_0_20px_-4px_var(--primary)]">
        <Sparkles className="size-4" />
      </div>
      <div>
        <p className="font-display text-sm font-bold tracking-wide">Job Agent</p>
        {!compact && <p className="text-[11px] text-muted-foreground">multi-agent career OS</p>}
      </div>
    </Link>
  );
}
