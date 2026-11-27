"use client";

/**
 * 数字のカウントアップ表示
 *   <CountUp value="78%" />  →  0% から 78% まで数字が増えていく
 * 文字列の中の最初の数字だけを動かし、前後の文字（"+", "%" など）はそのまま出す。
 * 数字が無い文字列（例: "実行中"）は、そのまま表示する。
 */
import { useEffect, useRef } from "react";
import { animate, useInView, useReducedMotion } from "motion/react";

export function CountUp({ value, duration = 1.2 }: { value: string | number; duration?: number }) {
  const text = String(value);
  // 正規表現で「前の文字」「数字」「後ろの文字」に分ける
  const m = text.match(/^(\D*)(\d+(?:\.\d+)?)(.*)$/);
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true }); // 画面に入ったら1回だけ動かす
  const reduce = useReducedMotion();

  useEffect(() => {
    if (!m || !inView || !ref.current) return;
    const [, prefix, num, suffix] = m;
    const target = Number(num);
    const decimals = num.includes(".") ? num.split(".")[1].length : 0;
    const el = ref.current;
    if (reduce) {
      el.textContent = text;
      return;
    }
    // animate(開始, 終了, 設定) は、途中の値を onUpdate で少しずつ渡してくれる
    const controls = animate(0, target, {
      duration,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: (v) => {
        el.textContent = `${prefix}${v.toFixed(decimals)}${suffix}`;
      },
    });
    return () => controls.stop();
    // m は text から作るので、text が変わったときだけ動かせばよい
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text, inView, reduce, duration]);

  // 最初の表示（サーバーで作る HTML）は最終値にしておく。JavaScript が動かない環境でも正しい数字が見える
  return <span ref={ref}>{text}</span>;
}
