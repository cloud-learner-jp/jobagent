/**
 * 読み上げ用の文章の下ごしらえ
 * ------------------------------------------------------------
 * エージェントの文章は少しずつ（ストリーミングで）届く。全部そろうのを待つと話し始めが遅いので、
 * 「。」「！」「？」や改行で文が区切れたら、その文から順に読み上げる。
 * 1文ずつに分けると、長い文章が途中で止まるブラウザの不具合も避けられる。
 */

// 文の終わり（句点・感嘆符・疑問符・改行）
const SENTENCE_END = /[^。！？!?\n]*[。！？!?\n]+/g;

/** たまった文章から、区切れた文を取り出す。区切れていない残りは rest に返す */
export function takeSentences(buffer: string): { sentences: string[]; rest: string } {
  const sentences: string[] = [];
  let consumed = 0;
  for (const m of buffer.matchAll(SENTENCE_END)) {
    sentences.push(m[0]);
    consumed = (m.index ?? 0) + m[0].length;
  }
  return { sentences: sentences.map(cleanForSpeech).filter(Boolean), rest: buffer.slice(consumed) };
}

/** 読み上げに向かない記号を取り除く（Markdown の記号、箇条書きの記号、URL など） */
export function cleanForSpeech(text: string): string {
  return text
    .replace(/https?:\/\/\S+/g, "") // URL は読まない
    .replace(/[*_`#>|]+/g, "") // Markdown の記号
    .replace(/^\s*[-・•]\s*/gm, "") // 箇条書きの記号
    .replace(/\s+/g, " ")
    .trim();
}
