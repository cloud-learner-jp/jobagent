import type { DashboardData } from "@/lib/types";
import { CountUp } from "@/components/motion/count-up";

// DashboardData["factDb"] で「DashboardData の factDb の部分の型」を取り出せる
type FactDb = DashboardData["factDb"];

const SEGMENTS: { key: keyof FactDb; label: string; color: string }[] = [
  { key: "confirmed", label: "確定", color: "var(--success)" },
  { key: "recalled", label: "想起", color: "var(--primary)" },
  { key: "learned", label: "学習済み", color: "var(--accent-cyan)" },
  { key: "estimated", label: "推定（書類不可）", color: "var(--warning)" },
];

export function FactDbCard({ factDb }: { factDb: FactDb }) {
  const total = SEGMENTS.reduce((sum, s) => sum + factDb[s.key], 0);
  const usable = factDb.confirmed + factDb.recalled + factDb.learned;

  // まだ何も記録していないとき（0で割らないように）
  if (total === 0) {
    return (
      <p className="py-6 text-center text-xs text-muted-foreground">
        まだ記録がありません。インタビューで経歴を登録しましょう。
      </p>
    );
  }

  return (
    <div>
      <div className="flex items-end justify-between">
        <p className="font-mono text-2xl font-semibold">
          <CountUp value={`${Math.round((usable / total) * 100)}%`} />
          <span className="ml-1.5 font-sans text-xs font-normal text-muted-foreground">が書類に使用可能</span>
        </p>
        <p className="text-xs text-muted-foreground">{total} 項目</p>
      </div>

      <div className="mt-3 flex h-2 overflow-hidden rounded-full bg-white/[0.05]">
        {SEGMENTS.map((s) => (
          <div key={s.key} style={{ width: `${(factDb[s.key] / total) * 100}%`, background: s.color }} />
        ))}
      </div>

      <div className="mt-3 grid grid-cols-2 gap-2">
        {SEGMENTS.map((s) => (
          <div key={s.key} className="flex items-center gap-2 text-xs">
            <span className="size-2 rounded-full" style={{ background: s.color }} />
            <span className="text-muted-foreground">{s.label}</span>
            <span className="ml-auto font-mono">{factDb[s.key]}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
