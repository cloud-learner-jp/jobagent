import { Search, Target, PenLine, ShieldCheck, UserCheck, TrendingUp, Bot, type LucideIcon } from "lucide-react";
import type { ActivityEvent, AgentKind } from "@/lib/types";
import { cn } from "@/lib/utils";

// Partial<...> は「全部のキーが無くてもよい」という型。無いものは Bot アイコンにする
const ICON: Partial<Record<AgentKind, LucideIcon>> = {
  collector: Search,
  matcher: Target,
  writer: PenLine,
  fact_checker: ShieldCheck,
  recruiter: UserCheck,
  improver: TrendingUp,
};

const VERDICT_STYLE = {
  ok: "text-success border-success/30 bg-success/10",
  rejected: "text-danger border-danger/30 bg-danger/10",
  info: "text-primary border-primary/30 bg-primary/10",
} as const;

export function ActivityFeed({ events }: { events: ActivityEvent[] }) {
  return (
    <ol className="relative space-y-4">
      {/* 縦のタイムライン線 */}
      <span className="absolute bottom-2 left-[13px] top-2 w-px bg-gradient-to-b from-primary/40 via-border to-transparent" />
      {events.map((e, i) => {
        const Icon = ICON[e.agent] ?? Bot; // ?? は「左が無ければ右を使う」
        const style = VERDICT_STYLE[e.verdict ?? "info"];
        return (
          <li key={e.id} className="relative flex gap-3">
            <span className={cn("z-10 grid size-7 shrink-0 place-items-center rounded-full border", style)}>
              <Icon className="size-3.5" />
            </span>
            <div className="min-w-0 pt-0.5">
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium">{e.agentName}</span>
                <span className="font-mono text-[10px] text-muted-foreground">{e.at}</span>
                {i === 0 && <span className="text-[10px] text-primary">LIVE</span>}
              </div>
              <p className="mt-0.5 text-xs leading-relaxed text-muted-foreground">{e.message}</p>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
