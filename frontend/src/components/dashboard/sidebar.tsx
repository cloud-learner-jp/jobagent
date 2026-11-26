"use client"; // 今いるページ（URL）を知るために client コンポーネントにする

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Briefcase,
  FileText,
  Database,
  MessagesSquare,
  GraduationCap,
  Settings,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";

type NavItem = {
  label: string;
  icon: LucideIcon;
  href?: string; // まだ作っていない画面は href なし
  count?: number;
};

const NAV: NavItem[] = [
  { label: "ダッシュボード", icon: LayoutDashboard, href: "/" },
  { label: "インタビュー", icon: MessagesSquare, href: "/interview" },
  { label: "求人", icon: Briefcase, count: 12 },
  { label: "書類", icon: FileText },
  { label: "経歴DB", icon: Database },
  { label: "学習", icon: GraduationCap },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="sticky top-0 hidden h-screen w-60 shrink-0 flex-col border-r border-border bg-black/20 px-3 py-5 lg:flex">
      <Link href="/" className="mb-8 flex items-center gap-2.5 px-2">
        <div className="grid size-8 place-items-center rounded-lg bg-gradient-to-br from-primary to-cyan text-primary-foreground">
          <Sparkles className="size-4" />
        </div>
        <div>
          <p className="text-sm font-semibold tracking-tight">Job Agent</p>
          <p className="text-[11px] text-muted-foreground">multi-agent career OS</p>
        </div>
      </Link>

      <nav className="flex flex-col gap-0.5">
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
            "flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] transition-colors",
            active
              ? "bg-white/[0.06] text-foreground"
              : "text-muted-foreground hover:bg-white/[0.04] hover:text-foreground",
            !item.href && "pointer-events-none opacity-60",
          );
          return item.href ? (
            <Link key={item.label} href={item.href} className={cls}>
              {body}
            </Link>
          ) : (
            <span key={item.label} className={cls}>
              {body}
            </span>
          );
        })}
      </nav>

      <div className="mt-auto">
        <span className="flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] text-muted-foreground opacity-60">
          <Settings className="size-4" />
          設定
        </span>
      </div>
    </aside>
  );
}
