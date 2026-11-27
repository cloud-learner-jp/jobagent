import { Bell, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Brand } from "./brand";
import { MobileNav } from "./mobile-nav";
import { UserAvatar } from "./user-avatar";
import { ThemeToggle } from "@/components/theme/theme-toggle";
import { VoiceToggle } from "@/components/voice/voice-toggle";

// 全画面共通のヘッダー。狭い画面ではメニューボタンとロゴを出し、検索欄は隠す
export function AppHeader({ status, userName }: { status: React.ReactNode; userName: string | null }) {
  return (
    <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-border bg-background/60 px-4 backdrop-blur-xl sm:px-6">
      <MobileNav />
      <Brand compact className="lg:hidden" />

      <div className="hidden h-8 w-56 shrink items-center whitespace-nowrap gap-2 rounded-lg border border-border bg-white/[0.03] px-2.5 text-xs text-muted-foreground md:flex xl:w-72">
        <Search className="size-3.5" />
        求人・書類・経歴を検索
        <kbd className="ml-auto rounded border border-border px-1 font-mono text-[10px]">⌘K</kbd>
      </div>
      <div className="ml-auto flex items-center gap-2">
        {/* 「◯◯中」は幅に余裕があるときだけ（1024px 前後ではボタンの文字が折り返していた） */}
        <div className="hidden xl:block">{status}</div>
        <VoiceToggle />
        <ThemeToggle />
        <Button size="icon" variant="ghost" aria-label="通知">
          <Bell />
        </Button>
        <UserAvatar name={userName} />
      </div>
    </header>
  );
}

// 「◯◯中」の光るピル
export function StatusPill({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 whitespace-nowrap rounded-full border border-primary/30 bg-primary/10 px-3 py-1 text-xs text-primary shadow-[0_0_20px_-6px_var(--primary)]">
      <span className="relative flex size-1.5">
        <span className="animate-ping-soft absolute inset-0 rounded-full bg-primary" />
        <span className="relative size-1.5 rounded-full bg-primary" />
      </span>
      {children}
    </div>
  );
}
