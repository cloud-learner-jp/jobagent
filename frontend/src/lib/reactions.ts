/**
 * アバターの反応（フキダシ・通知）の場面とセリフ
 * ------------------------------------------------------------
 * HANDOFF「将来のタスク：劇画テーマ」の「フキダシ」の表をもとにしている。
 * - フキダシは意味のある場面でだけ出す
 * - セリフは場面ごとに複数パターンからランダムに選び、同じセリフを短時間に繰り返さない
 * - 劇画テーマではフキダシ（差し戻し系はトゲトゲ＋集中線＋画面の揺れ）、シンプルでは普通の通知
 *
 * セリフはすべてオリジナル。既存の作品の決めゼリフに似せない（CLAUDE.md の規約）。
 */
import type { AvatarMood } from "./avatar";
import type { SavedFact } from "./types";

export type Scene =
  | "rejected" // 事実確認担当が根拠のない表現を差し戻した（⑤ができたら使う）
  | "estimated" // 推定（estimated）で記録した
  | "recalled" // 想起（recalled）で記録した
  | "initiative" // 作業が「自主提案」として記録された
  | "learned"; // 推定の項目が learnings で補強された（⑩ができたら使う）

type SceneDef = {
  lines: string[]; // 劇画のセリフ（ランダムに1つ）
  sfx: string; // 擬音
  spiky: boolean; // トゲトゲのフキダシ＋集中線＋揺れ
  mood: AvatarMood; // そのときのアバターの状態
  notice: string; // シンプルテーマの通知文
};

export const SCENES: Record<Scene, SceneDef> = {
  rejected: {
    lines: [
      "経歴を盛りすぎたら、許さないぜ",
      "根拠が、ない。書き直しだ",
      "裏の取れない一行は、置いていけ",
      "その言い方は、事実より一歩先を歩いてる",
    ],
    sfx: "ドンッ",
    spiky: true,
    mood: "sharp",
    notice: "根拠が確認できない表現を差し戻しました",
  },
  estimated: {
    lines: [
      "推定は書類には使わねえ。…覚えておけ",
      "「たぶん」は記録に残す。だが書類には載せない",
      "あやふやなまま書けば、面接で崩れる。控えておくぞ",
    ],
    sfx: "ギロッ",
    spiky: true,
    mood: "sharp",
    notice: "推定として記録しました。推定の項目は書類には使いません",
  },
  recalled: {
    lines: ["思い出したか。それでいい", "…そうだ。その線をたどれ", "記憶ってのは、引けば出てくるもんだ"],
    sfx: "ハッ",
    spiky: false,
    mood: "nodding",
    notice: "想起として記録しました",
  },
  initiative: {
    lines: ["その一言で、書類が変わる", "自分から動いた。そこが一番の武器だ", "言われる前にやった。…いい話だ"],
    sfx: "ズバッ",
    spiky: false,
    mood: "nodding",
    notice: "自主提案として記録しました。書類で強みになります",
  },
  learned: {
    lines: ["…やるじゃねえか", "穴を自分で埋めたか。悪くない"],
    sfx: "ニッ",
    spiky: false,
    mood: "nodding",
    notice: "学習で補強されました",
  },
};

/** 保存された事実から、反応する場面を決める（反応しないなら null） */
export function sceneForSaved(fact: SavedFact): Scene | null {
  if (fact.confidence === "estimated") return "estimated"; // 一番大事な警告を優先
  if (fact.initiative === "自主提案") return "initiative";
  if (fact.confidence === "recalled") return "recalled";
  return null;
}

// ── 出しすぎないためのルール ─────────────────────────────
export const BUBBLE_SHOW_MS = 3800; // 1つのフキダシを出しておく時間
const COOLDOWN_MS = 8000; // 次のフキダシまでの間隔
const URGENT_COOLDOWN_MS = 2500; // 差し戻し・推定は警告なので、短めの間隔でも出す
const SAME_LINE_MS = 10 * 60 * 1000; // 同じセリフは10分以内に繰り返さない

const lastShownAt = new Map<string, number>(); // セリフ → 最後に出した時刻
let lastBubbleAt = 0;

/** フキダシを出してよいか（前のフキダシからの間隔で判断） */
export function canShowBubble(scene: Scene, now: number): boolean {
  const wait = SCENES[scene].spiky ? URGENT_COOLDOWN_MS : COOLDOWN_MS;
  return now - lastBubbleAt >= wait;
}

/** 場面のセリフを1つ選ぶ。最近出したセリフは避け、全部最近なら一番古いものを使う */
export function pickLine(scene: Scene, now: number, random: () => number = Math.random): string {
  const lines = SCENES[scene].lines;
  const fresh = lines.filter((l) => now - (lastShownAt.get(l) ?? -Infinity) >= SAME_LINE_MS);
  const line =
    fresh.length > 0
      ? fresh[Math.floor(random() * fresh.length)]
      : [...lines].sort((a, b) => (lastShownAt.get(a) ?? 0) - (lastShownAt.get(b) ?? 0))[0];
  lastShownAt.set(line, now);
  lastBubbleAt = now;
  return line;
}
