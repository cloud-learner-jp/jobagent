"use client";

// 聞き取り中に入力欄に出す波形。声を拾っている間（active）は大きく揺れ、黙っている間は小さく静か
import { cn } from "@/lib/utils";

// 棒ごとの最大の高さ（中央ほど高い）と動きの遅れ。ばらつかせると波らしく見える
const BARS = [0.35, 0.6, 0.9, 0.55, 1, 0.7, 0.45, 0.85, 0.5, 0.3];

export function VoiceWave({ active, className }: { active: boolean; className?: string }) {
  return (
    <div aria-hidden className={cn("flex h-5 items-center gap-[3px]", className)}>
      {BARS.map((h, i) => (
        <span
          key={i}
          className={cn("voice-wave-bar w-[3px] rounded-full bg-primary", active ? "opacity-100" : "opacity-40")}
          style={
            {
              // 【TypeScript基本】CSS 変数（--h など）は style の型に無いので、React.CSSProperties として渡す
              "--h": active ? h : 0.15,
              animationDelay: `${(i * 97) % 600}ms`,
              animationPlayState: active ? "running" : "paused",
            } as React.CSSProperties
          }
        />
      ))}
    </div>
  );
}
