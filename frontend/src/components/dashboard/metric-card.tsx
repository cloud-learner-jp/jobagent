/**
 * 【TypeScript基本②：コンポーネント】
 * ------------------------------------------------------------
 * コンポーネント ＝「部品を作る関数」。HTMLのような見た目(JSX)を返す。
 * 外から受け取る値を props と呼び、その形を型で決めておく。
 *
 *   <MetricCard metric={...} index={0} />
 *   のように、HTMLタグと同じ感覚で使える。
 */
import { ArrowUpRight, ArrowDownRight, Minus } from "lucide-react";
import type { Metric } from "@/lib/types";
import { Card } from "@/components/ui/card";
import { CountUp } from "@/components/motion/count-up";
import { FadeIn } from "@/components/motion/fade-in";
import { cn } from "@/lib/utils";

// props の型。「metric と index を受け取る部品です」という宣言
type MetricCardProps = {
  metric: Metric;
  index: number;
};

// 引数の { metric, index } は props を分解して取り出す書き方（分割代入）
export function MetricCard({ metric, index }: MetricCardProps) {
  // trend の値に応じてアイコンを選ぶ
  const TrendIcon =
    metric.trend === "up" ? ArrowUpRight : metric.trend === "down" ? ArrowDownRight : Minus;

  return (
    // index で少しずつ表示を遅らせる（index は 0,1,2…）
    <FadeIn delay={0.15 + index * 0.08} className="h-full">
      <Card className="group relative h-full overflow-hidden p-4 transition-colors hover:border-border-strong sm:p-5">
        <p className="text-xs text-muted-foreground">{metric.label}</p>
        <p className="mt-2 font-mono text-2xl font-semibold tracking-tight sm:text-3xl">
          <CountUp value={metric.value} />
        </p>

        {/* delta が無いときは何も表示しない（&& の条件付き表示） */}
        {metric.delta && (
          <div className="mt-2 flex flex-wrap items-center gap-x-1.5 text-xs">
            <span
              className={cn(
                "inline-flex items-center gap-0.5 font-medium",
                metric.trend === "up" && "text-success",
                metric.trend === "down" && "text-danger",
                metric.trend === "flat" && "text-muted-foreground",
              )}
            >
              <TrendIcon className="size-3.5" />
              {metric.delta}
            </span>
            <span className="text-muted-foreground">{metric.hint}</span>
          </div>
        )}

        {/* 右上の装飾 */}
        <div className="pointer-events-none absolute -right-8 -top-8 size-24 rounded-full bg-primary/10 blur-2xl transition-opacity group-hover:opacity-100 sm:opacity-70" />
      </Card>
    </FadeIn>
  );
}
