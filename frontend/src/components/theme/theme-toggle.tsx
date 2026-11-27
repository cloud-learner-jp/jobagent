"use client";

// 画面右上のテーマ切り替え（シンプル / 劇画）
import { Smile, Zap, type LucideIcon } from "lucide-react";
import { THEMES, THEME_LABEL, type Theme } from "@/lib/theme";
import { cn } from "@/lib/utils";
import { useTheme } from "./theme-provider";

const ICON: Record<Theme, LucideIcon> = { simple: Smile, gekiga: Zap };

export function ThemeToggle() {
  const { theme, setTheme, ready } = useTheme();

  return (
    <div
      role="radiogroup"
      aria-label="アバターと画面のテーマ"
      className="flex h-8 items-center rounded-full border border-border bg-white/[0.03] p-0.5"
    >
      {THEMES.map((t) => {
        const Icon = ICON[t];
        const active = ready && theme === t;
        return (
          <button
            key={t}
            type="button"
            role="radio"
            aria-checked={active}
            aria-label={`${THEME_LABEL[t]}テーマ`}
            onClick={() => setTheme(t)}
            className={cn(
              "flex h-full items-center gap-1 whitespace-nowrap rounded-full px-2 text-[11px] transition-colors sm:px-2.5",
              active ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground",
            )}
          >
            <Icon className="size-3.5" />
            {/* 狭い画面ではアイコンだけ */}
            <span className="hidden sm:inline">{THEME_LABEL[t]}</span>
          </button>
        );
      })}
    </div>
  );
}
