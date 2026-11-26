/**
 * ブラウザ側から呼ぶ API（"use client" のコンポーネントから使う）
 * ------------------------------------------------------------
 * 【TypeScript基本③の応用：ストリーミングを受け取る】
 *
 * 普通の fetch は「全部届いてから」中身を読む。
 * チャットでは、AI の返事を1文字ずつ表示したいので、
 * res.body（ReadableStream）から少しずつ読み出す。
 *
 * サーバーは Server-Sent Events（SSE）形式で送ってくる：
 *   data: {"type":"text","delta":"こんに"}\n\n
 *   data: {"type":"text","delta":"ちは"}\n\n
 */
import type { FactProject, InterviewEvent } from "./types";

export async function streamInterview(
  sessionId: string,
  message: string,
  onEvent: (ev: InterviewEvent) => void, // イベントが届くたびに呼ばれる関数
  signal?: AbortSignal, // 途中で止めたいとき用
): Promise<void> {
  // 相対パス /api/... は next.config.ts の rewrites で FastAPI に転送される
  const res = await fetch("/api/interview/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ sessionId, message }),
    signal,
  });

  if (!res.ok || !res.body) {
    throw new Error(`API error: ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  // 届いた分だけ読み、"\n\n" で区切られた1イベントずつ処理する
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let sep: number;
    while ((sep = buffer.indexOf("\n\n")) !== -1) {
      const chunk = buffer.slice(0, sep);
      buffer = buffer.slice(sep + 2);
      const line = chunk.split("\n").find((l) => l.startsWith("data: "));
      if (!line) continue;
      onEvent(JSON.parse(line.slice(6)) as InterviewEvent);
    }
  }
}

export async function fetchFactProjects(): Promise<FactProject[]> {
  const res = await fetch("/api/factdb/projects", { cache: "no-store" });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return (await res.json()) as FactProject[];
}
