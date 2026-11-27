"use client";

/**
 * アバターの反応の表示
 *   劇画テーマ   … フキダシ（トゲトゲ / 丸）＋擬音。トゲトゲのときは集中線も出す
 *   シンプルテーマ … 普通の通知（セリフではなく、何が起きたかを素直に書く）
 * インタビュー画面のヘッダーの中（アバターの右、見出しの場所）に出す。親は relative にしておく
 */
import { AnimatePresence, motion } from "motion/react";
import { Info } from "lucide-react";
import { useTheme } from "@/components/theme/theme-provider";
import { MangaBubble } from "@/components/gekiga/manga-bubble";
import { SpeedLines } from "@/components/gekiga/speed-lines";
import type { Bubble } from "./use-avatar-reactions";

export function ReactionOverlay({ bubble }: { bubble: Bubble | null }) {
  const { theme } = useTheme();
  const gekiga = theme === "gekiga";

  return (
    // 読み上げソフトにも伝わるように aria-live。親（見出しの場所）いっぱいに重ね、操作は邪魔しない
    <div className="pointer-events-none absolute inset-0 z-20 flex items-center" aria-live="polite">
      <AnimatePresence>
        {bubble && gekiga && bubble.spiky && (
          // 集中線は一瞬だけ（出てすぐ消える）。出しっぱなしにすると、チャットの文字が読めなくなるため
          <motion.div
            key={`lines-${bubble.id}`}
            className="fixed inset-0 z-0"
            initial={{ opacity: 0, scale: 1.15 }}
            animate={{ opacity: [0, 0.8, 0], scale: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.9, times: [0, 0.2, 1] }}
          >
            <SpeedLines color="var(--foreground)" hole={0.62} seed={bubble.id} count={96} />
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence mode="wait">
        {bubble && (
          <div key={bubble.id} className="relative flex min-w-0 max-w-full">
            {gekiga ? (
              <MangaBubble text={bubble.text} sfx={bubble.sfx} spiky={bubble.spiky} size="sm" className="ml-1" />
            ) : (
              <motion.div
                className="flex max-w-md items-start gap-2 rounded-xl border border-border-strong bg-card/95 px-3 py-1.5 text-[11px] leading-snug shadow-lg backdrop-blur"
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
              >
                <Info className="mt-0.5 size-3.5 shrink-0 text-primary" />
                {bubble.notice}
              </motion.div>
            )}
          </div>
        )}
      </AnimatePresence>
    </div>
  );
}
