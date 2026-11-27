/**
 * エージェントのアバター（表情と状態）
 * ------------------------------------------------------------
 * 表情ごとの画像を、次の場所に置けば自動で差し替わる（無い表情は仮の SVG で表示）。
 *
 *   frontend/public/avatars/<テーマ>/<エージェント>/<表情>.png
 *   例：frontend/public/avatars/gekiga/interviewer/sharp.png
 *
 * 表情は5種類：normal（通常）/ talk（話す）/ think（考え中）/ sharp（鋭い目）/ nod（うなずき）
 * 「首をかしげる」は専用の画像を使わず、normal の画像を傾けて表す。
 */
import type { Theme } from "./theme";

export const EXPRESSIONS = ["normal", "talk", "think", "sharp", "nod"] as const;
export type Expression = (typeof EXPRESSIONS)[number];

// エージェントの種類（今は経歴インタビュー担当だけ。増えたらここに足す）
export type AvatarAgent = "interviewer";

/**
 * アバターの状態（SSE のイベントで変わる）
 *   idle     … 待機
 *   talking  … 文章を話している（text）→ 口パク
 *   thinking … ツールを使っている（tool）→ 考え中
 *   nodding  … 記録した（saved）→ うなずき
 *   tilting  … 選択肢を出した（choices）→ 首をかしげる
 *   sharp    … 差し戻し・推定の記録 → 鋭い目＋集中線
 */
export type AvatarMood = "idle" | "talking" | "thinking" | "nodding" | "tilting" | "sharp";

// 状態ごとに基本の表情を決める（口パクは talk と normal を交互に切り替える）
export const MOOD_EXPRESSION: Record<AvatarMood, Expression> = {
  idle: "normal",
  talking: "talk",
  thinking: "think",
  nodding: "nod",
  tilting: "normal",
  sharp: "sharp",
};

export function avatarImageSrc(theme: Theme, agent: AvatarAgent, expression: Expression): string {
  return `/avatars/${theme}/${agent}/${expression}.png`;
}
