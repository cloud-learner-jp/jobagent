"use client";

import { MotionConfig } from "motion/react";

// アニメーション全体の設定。reducedMotion="user"：OS で「動きを減らす」にしている人には動きを控える
export function MotionProvider({ children }: { children: React.ReactNode }) {
  return <MotionConfig reducedMotion="user">{children}</MotionConfig>;
}
