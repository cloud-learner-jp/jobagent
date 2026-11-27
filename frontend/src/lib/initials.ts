/**
 * 名前から英字のイニシャルを作る（右上のアバター用）
 *   "Taro Yamada" → "TY"、"hanako" → "H"
 * 名前に英字が無い（漢字だけ等）・名前が無いときは null を返し、画面では人の形のアイコンを出す。
 * 漢字の読み（ローマ字）は名前だけでは分からないので、推測で作らない。
 */
export function toInitials(name: string | null | undefined): string | null {
  if (!name) return null;
  const words = name.match(/[A-Za-z]+/g); // 英字のかたまりを取り出す（無ければ null）
  if (!words) return null;
  const first = words[0][0];
  const last = words.length > 1 ? words[words.length - 1][0] : "";
  return (first + last).toUpperCase();
}
