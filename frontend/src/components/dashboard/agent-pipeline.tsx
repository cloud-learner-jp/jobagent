import { ChevronRight } from "lucide-react";
import type { AgentInfo, AgentStatus } from "@/lib/types";
import { cn } from "@/lib/utils";

const DOT: Record<AgentStatus, string> = {
  running: "bg-primary",
  idle: "bg-success",
  waiting: "bg-muted-foreground/50",
  error: "bg-danger",
};

// エージェントの流れを横一列で表示（今どこが動いているか一目で分かる）
export function AgentPipeline({ agents }: { agents: AgentInfo[] }) {
  return (
    <div className="-mx-1 flex items-center gap-1 overflow-x-auto px-1.5 pb-1">
      {agents.map((a, i) => {
        const running = a.status === "running";
        return (
          <div key={a.kind} className="flex shrink-0 items-center gap-1 py-1.5">
            {/* 稼働中のカードは、外側の枠（glow-border）の縁をグラデーションの光が回る */}
            <div className={cn("rounded-lg", running && "glow-border")}>
              <div
                className={cn(
                  "flex items-center gap-2 rounded-lg border px-3 py-2",
                  running ? "border-transparent bg-card" : "border-border bg-white/[0.02]",
                )}
              >
                <span className="relative flex size-2">
                  {running && <span className="animate-ping-soft absolute inset-0 rounded-full bg-primary" />}
                  <span className={cn("relative size-2 rounded-full", DOT[a.status])} />
                </span>
                <div>
                  <p className="text-xs font-medium leading-none">{a.name}</p>
                  <p className="mt-1 font-mono text-[10px] leading-none text-muted-foreground">{a.lastRun}</p>
                </div>
              </div>
            </div>
            {i < agents.length - 1 && <ChevronRight className="size-3.5 text-muted-foreground/40" />}
          </div>
        );
      })}
    </div>
  );
}
