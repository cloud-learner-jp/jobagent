"use client";

/**
 * 劇画のフキダシ
 * ------------------------------------------------------------
 *   spiky=true  … トゲトゲのフキダシ（差し戻し・警告）
 *   spiky=false … 丸いフキダシ（通常）
 *   sfx         … 擬音（フキダシの外に、赤い太字で斜めに出す）
 *   size="sm"   … 小さめ（インタビュー画面のヘッダーの高さに収める）
 * 色は劇画テーマの変数：紙＝--foreground、墨＝--background、差し色＝--primary
 */
import { motion } from "motion/react";
import { cn } from "@/lib/utils";

// トゲトゲの形（星形）。外側と内側の半径を交互にして、トゲを作る
function spikyPoints(spikes = 22): string {
  const pts: string[] = [];
  for (let i = 0; i < spikes * 2; i++) {
    const angle = (i / (spikes * 2)) * Math.PI * 2;
    // トゲの長さを少しずつ変えて、手描きらしさを出す（i から決めるので毎回同じ形）
    const r = i % 2 === 0 ? 50 - ((i * 7) % 5) : 39;
    pts.push(`${(50 + Math.cos(angle) * r).toFixed(1)},${(50 + Math.sin(angle) * r).toFixed(1)}`);
  }
  return pts.join(" ");
}
const SPIKY = spikyPoints();

export function MangaBubble({
  text,
  sfx,
  spiky,
  className,
  tail = "left",
  size = "md",
}: {
  text: string;
  sfx?: string;
  spiky: boolean;
  className?: string;
  tail?: "left" | "none";
  size?: "sm" | "md";
}) {
  const sm = size === "sm";
  return (
    <motion.div
      className={cn("relative min-w-0", className)}
      initial={{ opacity: 0, scale: 0.4, rotate: spiky ? -6 : 0 }}
      animate={{ opacity: 1, scale: 1, rotate: 0 }}
      exit={{ opacity: 0, scale: 0.8 }}
      transition={{ type: "spring", stiffness: 520, damping: 18 }}
    >
      {spiky ? (
        <div className={cn("relative", sm ? "px-7 py-2.5" : "px-10 py-8")}>
          <svg viewBox="0 0 100 100" preserveAspectRatio="none" className="absolute inset-0 size-full" aria-hidden>
            <polygon
              points={SPIKY}
              fill="var(--foreground)"
              stroke="var(--background)"
              strokeWidth="2.5"
              vectorEffect="non-scaling-stroke"
              strokeLinejoin="miter"
            />
          </svg>
          <p
            className={cn(
              "relative text-center font-black leading-snug text-background [word-break:auto-phrase]",
              sm ? "text-xs" : "max-w-64 text-sm",
            )}
          >
            {text}
          </p>
        </div>
      ) : (
        <div className="relative">
          <p
            className={cn(
              "relative rounded-[50%] border-[3px] border-background bg-foreground text-center font-bold leading-snug text-background shadow-[3px_3px_0_0_var(--primary)] [word-break:auto-phrase]",
              sm ? "px-5 py-1.5 text-xs" : "max-w-72 px-7 py-4 text-sm",
            )}
          >
            {text}
          </p>
          {tail === "left" && (
            <svg viewBox="0 0 20 20" className="absolute -left-3 top-1/2 size-5 -translate-y-1/2" aria-hidden>
              <path d="M20 4 L0 10 L20 16 Z" fill="var(--foreground)" stroke="var(--background)" strokeWidth="2.5" strokeLinejoin="miter" />
              <path d="M19 6 L19 14" stroke="var(--foreground)" strokeWidth="3" />
            </svg>
          )}
        </div>
      )}

      {sfx && (
        <motion.span
          className={cn("sfx absolute select-none", sm ? "-right-1 -top-3 text-lg" : "-right-2 -top-5 text-2xl")}
          initial={{ opacity: 0, scale: 2 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ delay: 0.05, type: "spring", stiffness: 600, damping: 14 }}
          aria-hidden
        >
          {sfx}
        </motion.span>
      )}
    </motion.div>
  );
}
