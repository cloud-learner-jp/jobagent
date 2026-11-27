/**
 * 「マイクが拾った声が、エージェント自身の読み上げ（スピーカーの音）か」を見分ける
 * ------------------------------------------------------------
 * 会話モードでは、エージェントが話している最中も聞き取っておき、ユーザーが話し始めたら読み上げを止める（割り込み）。
 * ただしスピーカーを使っていると、マイクはエージェントの声も拾う。拾った文が、いま読み上げている文章と
 * ほとんど同じなら「エージェントの声」とみなして無視する。
 *
 * 見分け方：2文字ずつの組（「経歴」「歴の」…）に分け、そのうち何割が読み上げ中の文章に含まれるかを見る。
 * 音声認識は、漢字とかなの違い・聞き間違いがあるので、完全一致ではなく割合で判断する。
 */

// 句読点・記号・空白を除き、英数字は半角・小文字にそろえる
export function normalizeForEcho(text: string): string {
  return text
    .normalize("NFKC")
    .toLowerCase()
    .replace(/[\s、。，．,.!?！？「」『』（）()【】・…ー〜~\-:：;；"'“”‘’]/g, "");
}

function bigrams(text: string): string[] {
  const out: string[] = [];
  for (let i = 0; i < text.length - 1; i++) out.push(text.slice(i, i + 2));
  return out;
}

// 拾った文字がこれより短いうちは判断しない（「えっと」の途中などで、割り込みと決めつけない）
export const MIN_BARGE_IN_CHARS = 3;
// 2文字の組のうち、この割合以上が読み上げ中の文章にあれば「エージェントの声」
const ECHO_RATIO = 0.5;

/** heard（マイクが拾った文）が、spoken（読み上げ中・読み上げた文章）の聞き取りっぽいか */
export function isLikelyEcho(heard: string, spoken: string): boolean {
  const h = normalizeForEcho(heard);
  if (h.length < MIN_BARGE_IN_CHARS) return true; // 短すぎて分からない → まだ割り込みにしない
  const s = normalizeForEcho(spoken);
  if (!s) return false;
  const grams = bigrams(h);
  const hit = grams.filter((g) => s.includes(g)).length;
  return hit / grams.length >= ECHO_RATIO;
}
