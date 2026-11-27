"use client"; // 今いるページ（URL）を知るために client コンポーネントにする

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Settings } from "lucide-react";
import { cn } from "@/lib/utils";
import { NAV } from "./nav-items";
import { Brand } from "./brand";

/**
 * メニューの項目を並べる部品。PC のサイドバーとスマホのメニューの両方で使う。
 * onNavigate：項目を押したときに呼ぶ関数（スマホのメニューを閉じるのに使う）
 */
export function NavList({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <nav className="flex flex-col gap-0.5" aria-label="メインメニュー">
      {NAV.map((item) => {
        const active = item.href === pathname;
        const body = (
          <>
            <item.icon className="size-4" />
            <span className="flex-1">{item.label}</span>
            {item.count !== undefined && (
              <span className="rounded-md bg-primary/15 px-1.5 text-[11px] text-primary">{item.count}</span>
            )}
            {!item.href && <span className="text-[10px] text-muted-foreground/60">準備中</span>}
          </>
        );
        const cls = cn(
          "relative flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] transition-colors",
          active
            ? "bg-white/[0.06] text-foreground"
            : "text-muted-foreground hover:bg-white/[0.04] hover:text-foreground",
          !item.href && "pointer-events-none opacity-60",
        );
        return item.href ? (
          <Link
            key={item.label}
            href={item.href}
            className={cls}
            aria-current={active ? "page" : undefined}
            onClick={onNavigate}
          >
            {/* 今いるページの左端に光る線 */}
            {active && (
              <span className="absolute inset-y-1.5 left-0 w-0.5 rounded-full bg-gradient-to-b from-primary to-cyan shadow-[0_0_8px_var(--primary)]" />
            )}
            {body}
          </Link>
        ) : (
          <span key={item.label} className={cls}>
            {body}
          </span>
        );
      })}
    </nav>
  );
}

// 設定（希望条件など）への入口。メニューの一番下
export function SettingsItem({ onNavigate }: { onNavigate?: () => void }) {
  const active = usePathname() === "/settings";
  return (
    <Link
      href="/settings"
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] transition-colors",
        active ? "bg-white/[0.06] text-foreground" : "text-muted-foreground hover:bg-white/[0.04] hover:text-foreground",
      )}
    >
      <Settings className="size-4" />
      設定
    </Link>
  );
}

// PC（lg 以上）で左に固定表示するサイドバー。狭い画面ではヘッダーのメニューボタン（MobileNav）を使う
export function Sidebar() {
  return (
    <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-border bg-black/30 px-3 py-5 backdrop-blur-xl lg:flex">
      <Brand className="mb-8 px-2" />
      <NavList />
      <div className="mt-auto">
        <SettingsItem />
      </div>
    </aside>
  );
}
