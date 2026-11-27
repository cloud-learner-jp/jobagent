"use client";

/**
 * 表示されたときに、下からふわっと浮かび上がる枠（Framer Motion ＝ motion ライブラリ）
 * ------------------------------------------------------------
 * motion.div は「アニメーションできる div」。
 *   initial … 最初の状態（透明・少し下）
 *   animate … 最後の状態（不透明・元の位置）
 * delay（秒）をずらして並べると、順番に現れる。
 *
 * サーバーコンポーネント（page.tsx）からは、この部品で囲むだけで使える。
 */
import { motion } from "motion/react";

export function FadeIn({
  children,
  delay = 0,
  className,
}: {
  children: React.ReactNode;
  delay?: number;
  className?: string;
}) {
  return (
    <motion.div
      className={className}
      initial={{ opacity: 0, y: 14, filter: "blur(4px)" }}
      animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
      transition={{ duration: 0.6, delay, ease: [0.22, 1, 0.36, 1] }}
    >
      {children}
    </motion.div>
  );
}
