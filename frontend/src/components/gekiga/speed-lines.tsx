/**
 * 集中線（画面の外側から中心へ向かう黒い線）
 * ------------------------------------------------------------
 * 線の太さ・長さは「種（seed）」から計算する疑似乱数で決める。
 * Math.random() を使うと、サーバーとブラウザで違う絵になり表示エラー（ハイドレーションの不一致）になるため。
 */
import { useMemo } from "react";
import { cn } from "@/lib/utils";

// 種から毎回同じ並びの数を出す、小さな疑似乱数（mulberry32）
function seeded(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function SpeedLines({
  className,
  count = 72,
  seed = 7,
  // 中心の空白の大きさ（0〜1）。大きいほど線が短くなる
  hole = 0.42,
  color = "var(--foreground)",
}: {
  className?: string;
  count?: number;
  seed?: number;
  hole?: number;
  color?: string;
}) {
  // 【TypeScript基本②の応用：useMemo】重い計算の結果を覚えておき、値が変わったときだけ計算し直す
  const wedges = useMemo(() => {
    const rand = seeded(seed);
    const out: string[] = [];
    for (let i = 0; i < count; i++) {
      const angle = (i / count) * Math.PI * 2 + rand() * 0.05;
      const width = 0.004 + rand() * 0.018; // 線の太さ（角度）
      const inner = hole + rand() * 0.25; // 線の内側の端（中心からの距離）
      const r0 = 0.5 * inner;
      const r1 = 0.75; // 外側は枠の外まで
      const tip = [50 + Math.cos(angle) * r0 * 100, 50 + Math.sin(angle) * r0 * 100];
      const a = [50 + Math.cos(angle - width) * r1 * 100, 50 + Math.sin(angle - width) * r1 * 100];
      const b = [50 + Math.cos(angle + width) * r1 * 100, 50 + Math.sin(angle + width) * r1 * 100];
      out.push(`M${tip[0].toFixed(2)} ${tip[1].toFixed(2)} L${a[0].toFixed(2)} ${a[1].toFixed(2)} L${b[0].toFixed(2)} ${b[1].toFixed(2)} Z`);
    }
    return out;
  }, [count, seed, hole]);

  return (
    <svg
      viewBox="0 0 100 100"
      preserveAspectRatio="none"
      className={cn("pointer-events-none absolute inset-0 size-full", className)}
      aria-hidden
    >
      {wedges.map((d, i) => (
        <path key={i} d={d} fill={color} />
      ))}
    </svg>
  );
}
