"use client";

/**
 * ダッシュボードの「インタビューへの入口」カード
 * ------------------------------------------------------------
 * - アバター（今は簡易な丸顔。テーマ切り替えのタスクでキャラクターに差し替える予定）
 * - 次に聞きたいことの予告（バックエンドが未入力の項目から作る）
 * - 経歴DBの充実度ゲージ
 * - 「インタビューを続ける」ボタン（光って、ホバーで少し浮く）
 */
import Link from "next/link";
import { motion } from "motion/react";
import { ArrowRight, MessagesSquare } from "lucide-react";
import type { InterviewProgress } from "@/lib/types";
import { CountUp } from "@/components/motion/count-up";

export function InterviewEntryCard({ progress }: { progress: InterviewProgress }) {
  const started = progress.totalItems > 0;

  return (
    <div className="glow-border rounded-2xl">
      <div className="relative overflow-hidden rounded-2xl border border-border-strong bg-card/80 p-5 backdrop-blur-xl sm:p-6">
        {/* 奥の光 */}
        <div className="pointer-events-none absolute -right-24 -top-24 size-72 rounded-full bg-primary/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 left-1/3 size-72 rounded-full bg-cyan/10 blur-3xl" />

        <div className="relative flex flex-col gap-5 md:flex-row md:items-center md:gap-8">
          {/* アバターとフキダシ */}
          <div className="flex min-w-0 flex-1 items-start gap-4">
            <InterviewerAvatar />
            <div className="min-w-0 flex-1">
              <p className="flex items-center gap-1.5 text-[11px] text-primary">
                <MessagesSquare className="size-3.5" />⑨ 経歴インタビュー担当
              </p>
              <h2 className="mt-1 font-display text-lg font-bold leading-snug [word-break:auto-phrase] sm:text-xl">
                {started ? "次は、ここを聞かせてください" : "まずは、あなたの経歴を聞かせてください"}
              </h2>
              {/* 次に聞きたいこと（フキダシ） */}
              <motion.div
                className="relative mt-3 rounded-xl rounded-tl-sm border border-border-strong bg-white/[0.04] px-4 py-3 text-sm leading-relaxed"
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.5, duration: 0.5 }}
              >
                <span className="mr-2 inline-block rounded-md bg-primary/15 px-1.5 py-0.5 align-middle text-[10px] text-primary">
                  {progress.nextTopic}
                </span>
                <span className="break-words">{progress.nextQuestion}</span>
              </motion.div>
            </div>
          </div>

          {/* 充実度ゲージとボタン */}
          <div className="flex shrink-0 flex-col gap-4 md:w-72">
            <div>
              <div className="flex items-end justify-between">
                <p className="text-xs text-muted-foreground">経歴DBの充実度</p>
                <p className="font-mono text-2xl font-semibold">
                  <CountUp value={`${progress.completeness}%`} />
                </p>
              </div>
              <div
                className="mt-2 h-2.5 overflow-hidden rounded-full bg-white/[0.06]"
                role="progressbar"
                aria-label="経歴DBの充実度"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={progress.completeness}
              >
                <motion.div
                  className="h-full rounded-full bg-gradient-to-r from-primary to-cyan shadow-[0_0_12px_var(--accent-cyan)]"
                  initial={{ width: 0 }}
                  animate={{ width: `${progress.completeness}%` }}
                  transition={{ duration: 1.2, delay: 0.3, ease: [0.16, 1, 0.3, 1] }}
                />
              </div>
              <p className="mt-1.5 text-[11px] text-muted-foreground">
                {started
                  ? `${progress.totalItems} 項目中 ${progress.filledItems} 項目を記録済み`
                  : "まだ記録がありません"}
              </p>
            </div>

            <Link
              href="/interview"
              className="glow-button inline-flex h-11 items-center justify-center gap-2 rounded-xl px-5 text-sm font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan/70 focus-visible:ring-offset-2 focus-visible:ring-offset-background"
            >
              {started ? "インタビューを続ける" : "インタビューを始める"}
              <ArrowRight className="size-4" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}

// 簡易なアバター（丸顔）。ゆっくり上下にふわふわ動く
function InterviewerAvatar() {
  return (
    <motion.div
      className="relative shrink-0"
      animate={{ y: [0, -4, 0] }}
      transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
      aria-hidden
    >
      <div className="avatar-ring size-16 rounded-full p-[2px] sm:size-20">
        <div className="grid size-full place-items-center rounded-full bg-gradient-to-br from-muted to-background">
          <svg viewBox="0 0 64 64" className="size-10 sm:size-12">
            <circle cx="32" cy="32" r="24" fill="var(--card)" stroke="var(--border-strong)" />
            <circle cx="24" cy="30" r="3" fill="var(--foreground)" />
            <circle cx="40" cy="30" r="3" fill="var(--foreground)" />
            <path d="M24 40 Q32 46 40 40" stroke="var(--accent-cyan)" strokeWidth="2.5" fill="none" strokeLinecap="round" />
          </svg>
        </div>
      </div>
      {/* 「話しかけ中」を示す小さな点 */}
      <span className="absolute bottom-1 right-1 flex size-3">
        <span className="animate-ping-soft absolute inset-0 rounded-full bg-success" />
        <span className="relative size-3 rounded-full border-2 border-card bg-success" />
      </span>
    </motion.div>
  );
}
