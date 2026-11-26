import { Bell, Search } from "lucide-react";
import { Button } from "@/components/ui/button";

// 全画面共通のヘッダー
export function AppHeader({ status, initial }: { status: React.ReactNode; initial: string }) {
  return (
    <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-border bg-background/70 px-6 backdrop-blur-xl">
      <div className="flex h-8 w-72 items-center gap-2 rounded-lg border border-border bg-white/[0.03] px-2.5 text-xs text-muted-foreground">
        <Search className="size-3.5" />
        求人・書類・経歴を検索
        <kbd className="ml-auto rounded border border-border px-1 font-mono text-[10px]">⌘K</kbd>
      </div>
      <div className="ml-auto flex items-center gap-2">
        {status}
        <Button size="icon" variant="ghost" aria-label="通知">
          <Bell />
        </Button>
        <div className="grid size-8 place-items-center rounded-full bg-gradient-to-br from-primary/80 to-cyan/80 text-xs font-semibold text-primary-foreground">
          {initial}
        </div>
      </div>
    </header>
  );
}

// 「◯◯中」の光るピル
export function StatusPill({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs text-primary">
      <span className="relative flex size-1.5">
        <span className="animate-ping-soft absolute inset-0 rounded-full bg-primary" />
        <span className="relative size-1.5 rounded-full bg-primary" />
      </span>
      {children}
    </div>
  );
}
