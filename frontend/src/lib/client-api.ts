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
import type {
  Confidence, CreateDocumentInput, DocumentEvent, DocumentItem, FactLabelUpdated, FactProject, HistoryMessage,
  InterviewEvent, JobEvent, JobItem, JobStatus, LearningInput, LearningItem, Preferences, SavedFact,
} from "./types";

/**
 * POST して、SSE のイベントを1つずつ onEvent に渡す（インタビュー・求人の採点で共通）
 * 【TypeScript基本】ジェネリクス <E>：どの種類のイベントでも使える関数にする
 */
async function postSse<E>(
  path: string,
  body: unknown,
  onEvent: (ev: E) => void,
  signal?: AbortSignal,
): Promise<void> {
  // 相対パス /api/... は next.config.ts の rewrites で FastAPI に転送される
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });

  if (!res.ok || !res.body) {
    throw new Error(await errorMessage(res));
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
      onEvent(JSON.parse(line.slice(6)) as E);
    }
  }
}

// FastAPI のエラー（{"detail": "..."}）から、画面に出す文を取り出す
async function errorMessage(res: Response): Promise<string> {
  try {
    const body = (await res.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    // JSON でなければ、番号だけ出す
  }
  return `API error: ${res.status}`;
}

export function streamInterview(
  sessionId: string,
  message: string,
  onEvent: (ev: InterviewEvent) => void, // イベントが届くたびに呼ばれる関数
  signal?: AbortSignal, // 途中で止めたいとき用
): Promise<void> {
  return postSse<InterviewEvent>("/api/interview/chat", { sessionId, message }, onEvent, signal);
}

/** 保存した会話を読む（バックエンドの再起動・ページの再読み込みの後に、続きから出す）。無ければ null */
export async function fetchInterviewHistory(sessionId: string): Promise<HistoryMessage[] | null> {
  try {
    const res = await fetch(`/api/interview/sessions/${encodeURIComponent(sessionId)}/messages`, { cache: "no-store" });
    if (!res.ok) return null;
    const body = (await res.json()) as { messages: HistoryMessage[] };
    return body.messages.length ? body.messages : null;
  } catch {
    return null; // 読めなければ、新しく始める
  }
}

// ── 求人（/jobs） ─────────────────────────────────
/** 求人の本文を登録して採点する（進み具合を onEvent で受け取る） */
export function streamCreateJob(rawText: string, onEvent: (ev: JobEvent) => void): Promise<void> {
  return postSse<JobEvent>("/api/jobs", { rawText }, onEvent);
}

/** 採点し直す */
export function streamRescoreJob(jobId: string, onEvent: (ev: JobEvent) => void): Promise<void> {
  return postSse<JobEvent>(`/api/jobs/${encodeURIComponent(jobId)}/score`, {}, onEvent);
}

/** 求人の一覧を読み直す（採点の結果が届かなかったときなど） */
export async function fetchJobs(): Promise<JobItem[]> {
  const res = await fetch("/api/jobs", { cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res));
  return (await res.json()) as JobItem[];
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return (await res.json()) as T;
}

export function postJobFeedback(jobId: string, rating: "up" | "down", reason?: string): Promise<JobItem> {
  return postJson<JobItem>(`/api/jobs/${encodeURIComponent(jobId)}/feedback`, { rating, reason: reason || null });
}

export function savePreferences(prefs: Preferences): Promise<Preferences> {
  return postJson<Preferences>("/api/preferences", prefs);
}

export function postJobStatus(jobId: string, status: JobStatus): Promise<JobItem> {
  return postJson<JobItem>(`/api/jobs/${encodeURIComponent(jobId)}/status`, { status });
}

export async function fetchFactProjects(): Promise<FactProject[]> {
  const res = await fetch("/api/factdb/projects", { cache: "no-store" });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return (await res.json()) as FactProject[];
}

// ── 応募書類（/documents） ─────────────────────────────────
/** 書類を作る（④書く → ⑤裏を取る → ⑤'人事 の掛け合いを onEvent で受け取る） */
export function streamCreateDocument(input: CreateDocumentInput, onEvent: (ev: DocumentEvent) => void): Promise<void> {
  return postSse<DocumentEvent>("/api/documents", input, onEvent);
}

/** 書類の一覧を読み直す（掛け合いの途中で接続が切れたときなど） */
export async function fetchDocuments(): Promise<DocumentItem[]> {
  const res = await fetch("/api/documents", { cache: "no-store" });
  if (!res.ok) throw new Error(await errorMessage(res));
  return (await res.json()) as DocumentItem[];
}

// ── 自己学習（/learning） ─────────────────────────────────
/** 作る（id が null）・直す。保存した結果を返す */
export async function saveLearning(id: number | null, input: LearningInput): Promise<LearningItem> {
  const res = await fetch(id === null ? "/api/learnings" : `/api/learnings/${id}`, {
    method: id === null ? "POST" : "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return (await res.json()) as LearningItem;
}

export async function deleteLearning(id: number): Promise<void> {
  const res = await fetch(`/api/learnings/${id}`, { method: "DELETE" });
  if (!res.ok) throw new Error(await errorMessage(res));
}

/** GitHub のリポジトリを読んで解析する（10〜30秒かかる）。解析後の自己学習を返す */
export function analyzeLearningLink(learningId: number, linkId: number): Promise<LearningItem> {
  return postJson<LearningItem>(`/api/learnings/${learningId}/links/${linkId}/analyze`, {});
}

// ── 確からしさラベルを本人が直す（インタビューの保存チップから） ──────────
/** AI を通さずに、その事実のラベルを変える。記録には「手動修正」として残る */
export async function relabelFact(
  kind: SavedFact["kind"],
  entityId: string,
  confidence: Confidence,
  sessionId?: string | null,
): Promise<FactLabelUpdated> {
  // ツールの ID は「P001:3」の形。URL に入れるので encodeURIComponent で安全な形にする
  const res = await fetch(`/api/factdb/facts/${kind}/${encodeURIComponent(entityId)}/label`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confidence, sessionId: sessionId ?? null }),
  });
  if (!res.ok) throw new Error(await errorMessage(res));
  return (await res.json()) as FactLabelUpdated;
}
