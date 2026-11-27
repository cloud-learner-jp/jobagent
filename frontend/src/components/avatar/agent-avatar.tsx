"use client";

/**
 * エージェントのアバター（テーマ・表情・動きをまとめた部品）
 * ------------------------------------------------------------
 *   <AgentAvatar agent="interviewer" mood="talking" size={64} />
 *
 * - テーマ（シンプル / 劇画）は useTheme() から読む
 * - mood（状態）から表情を決め、動きを付ける（口パク・うなずき・首をかしげる など）
 * - 絵は「仮の SVG を下に描き、その上に画像を重ねる」。
 *   public/avatars/<テーマ>/<エージェント>/<表情>.png があれば画像が見え、無ければ SVG のまま
 */
import { useEffect, useState } from "react";
import { motion, type TargetAndTransition } from "motion/react";
import { EXPRESSIONS, MOOD_EXPRESSION, avatarImageSrc, type AvatarAgent, type AvatarMood, type Expression } from "@/lib/avatar";
import type { Theme } from "@/lib/theme";
import { cn } from "@/lib/utils";
import { useTheme } from "@/components/theme/theme-provider";
import { SpeedLines } from "@/components/gekiga/speed-lines";
import { SimpleFace } from "./placeholder-simple";
import { GekigaFace } from "./placeholder-gekiga";
import { AgentAccessory } from "./agent-accessory";

// 状態ごとの動き（motion の animate に渡す）
const MOTION: Record<AvatarMood, TargetAndTransition> = {
  idle: { rotate: 0, y: 0, scale: 1 },
  talking: { rotate: 0, y: [0, -1.5, 0], scale: 1, transition: { duration: 0.35, repeat: Infinity } },
  thinking: { rotate: [0, -3, 0, 3, 0], y: 0, scale: 1, transition: { duration: 2.4, repeat: Infinity } },
  nodding: { rotate: 0, y: [0, 6, 0, 5, 0], scale: 1, transition: { duration: 0.9 } },
  tilting: { rotate: -12, y: 0, scale: 1, transition: { type: "spring", stiffness: 200, damping: 12 } },
  sharp: { rotate: 0, y: 0, scale: [1, 1.12, 1.04], transition: { duration: 0.35 } },
};

export function AgentAvatar({
  agent = "interviewer",
  mood = "idle",
  size = 64,
  className,
}: {
  agent?: AvatarAgent;
  mood?: AvatarMood;
  size?: number;
  className?: string;
}) {
  const { theme, ready } = useTheme();
  const expression = useExpression(mood);
  const gekiga = theme === "gekiga";

  return (
    // data-mood：今の状態（画面の確認やテストで見る）
    <div data-mood={mood} className={cn("relative shrink-0", className)} style={{ width: size, height: size }}>
      {/* 劇画：鋭い目のときは後ろに集中線 */}
      {gekiga && mood === "sharp" && (
        <motion.div
          className="absolute -inset-[45%]"
          initial={{ opacity: 0, scale: 0.6 }}
          animate={{ opacity: 1, scale: 1 }}
          aria-hidden
        >
          <SpeedLines color="var(--foreground)" hole={0.5} seed={11} />
        </motion.div>
      )}

      <motion.div className="relative size-full" animate={MOTION[mood]} style={{ transformOrigin: "50% 85%" }}>
        <div
          className={cn(
            "size-full overflow-hidden",
            gekiga
              ? "rounded-md border-[3px] border-foreground shadow-[3px_3px_0_0_var(--primary)]"
              : "avatar-ring rounded-full p-[2px]",
          )}
        >
          <div className={cn("relative size-full overflow-hidden", !gekiga && "rounded-full bg-background")}>
            {/* テーマを読み終える前は描かない（シンプル→劇画の絵の入れ替わりを見せない） */}
            {ready && <Face theme={theme} agent={agent} expression={expression} />}
          </div>
        </div>
      </motion.div>
    </div>
  );
}

/**
 * 状態から表情を決める。口パク（talking）のときは talk と normal を短い間隔で交互に出す
 * 【TypeScript基本②の応用：自作のフック】use で始まる関数に useState / useEffect をまとめると、部品から使い回せる
 */
function useExpression(mood: AvatarMood): Expression {
  const [mouthOpen, setMouthOpen] = useState(true);

  useEffect(() => {
    if (mood !== "talking") return;
    const timer = setInterval(() => setMouthOpen((v) => !v), 140);
    return () => clearInterval(timer);
  }, [mood]);

  if (mood === "talking") return mouthOpen ? "talk" : "normal";
  return MOOD_EXPRESSION[mood];
}

// 読み込みに失敗した画像の URL を覚えておき、同じ画像を何度も取りに行かない
const missing = new Set<string>();

function Face({ theme, agent, expression }: { theme: Theme; agent: AvatarAgent; expression: Expression }) {
  // 読み込めた画像の URL
  const [loaded, setLoaded] = useState<Set<string>>(() => new Set());
  const [, rerender] = useState(0);

  return (
    <>
      {/* 下：仮の SVG（常に描く。今の表情の画像が無ければ、これが見える） */}
      {theme === "gekiga" ? <GekigaFace expression={expression} /> : <SimpleFace expression={expression} />}
      {/* エージェントごとの小物（帽子・メガネ・ペン）。同じ顔でも誰か見分けられるように */}
      <AgentAccessory agent={agent} theme={theme} />

      {/* 上：5つの表情の画像を最初にまとめて読み込み、今の表情だけを見せる。
          口パクで talk と normal を素早く切り替えても、読み直しによるちらつきが出ない */}
      {EXPRESSIONS.map((e) => {
        const src = avatarImageSrc(theme, agent, e);
        if (missing.has(src)) return null;
        return (
          // public の画像をそのまま重ねるだけなので、next/image の最適化は使わない
          // eslint-disable-next-line @next/next/no-img-element
          <img
            key={src}
            src={src}
            alt=""
            draggable={false}
            className={cn(
              "absolute inset-0 size-full object-cover",
              e === expression && loaded.has(src) ? "opacity-100" : "opacity-0",
            )}
            onLoad={() => setLoaded((prev) => new Set(prev).add(src))}
            onError={() => {
              missing.add(src);
              rerender((n) => n + 1);
            }}
          />
        );
      })}
    </>
  );
}
