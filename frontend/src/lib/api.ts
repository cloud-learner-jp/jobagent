/**
 * 【TypeScript基本③：fetch で API を呼ぶ】
 * ------------------------------------------------------------
 * fetch(URL) でバックエンドにリクエストを送り、JSON を受け取る。
 *
 *   async / await … 「通信が終わるまで待つ」ための書き方
 *   Promise<T>     … 「あとで T 型の値が届く」という約束の型
 *
 * ※ このファイルはサーバー側（page.tsx）から呼ぶ。
 *   ブラウザ側から呼ぶものは client-api.ts にある。
 */
import type {
  DashboardData, DocumentItem, FactProject, JobItem, JobSample, LearningItem, LlmProvider, Preferences, Profile,
} from "./types";
import { mockDashboard } from "./mock";

// 接続先は環境変数で切り替える（.env.local に書く）
//   ローカル: http://localhost:8000
//   AWS     : 内部ALBやサービスディスカバリのURL
const API_BASE = process.env.API_BASE_URL ?? "http://localhost:8000";

// 戻り値の型に「デモデータかどうか」を付けて返す
export type ApiResult<T> = { data: T; isDemo: boolean };

export async function getDashboard(): Promise<ApiResult<DashboardData>> {
  try {
    const res = await fetch(`${API_BASE}/api/dashboard`, {
      // 毎回最新を取りに行く（キャッシュしない）
      cache: "no-store",
    });

    // HTTPステータスが 200番台以外ならエラー扱い
    if (!res.ok) {
      throw new Error(`API error: ${res.status}`);
    }

    // res.json() の結果は型が分からない（any）ので、
    // 「これは DashboardData です」と宣言して受け取る
    const data = (await res.json()) as DashboardData;
    return { data, isDemo: false };
  } catch (err) {
    // バックエンドが起動していないときはデモデータで画面を出す
    console.warn("[api] backend に接続できないためデモデータを表示します:", err);
    return { data: mockDashboard, isDemo: true };
  }
}

// ジェネリクス <T>：「どんな型でも受け取れる関数」を作る書き方。
// getJson<FactProject[]>(...) と呼ぶと、戻り値が FactProject[] 型になる。
async function getJson<T>(path: string, fallback: T): Promise<{ data: T; ok: boolean }> {
  try {
    const res = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return { data: (await res.json()) as T, ok: true };
  } catch (err) {
    console.warn(`[api] ${path} に接続できません:`, err);
    return { data: fallback, ok: false };
  }
}

export async function getFactProjects() {
  return getJson<FactProject[]>("/api/factdb/projects", []);
}

export async function getInterviewStatus() {
  return getJson<{ provider: LlmProvider }>("/api/interview/status", { provider: "demo" });
}

// 求人の一覧（点数の高い順）と、デモ用の求人サンプル
export async function getJobs() {
  return getJson<JobItem[]>("/api/jobs", []);
}

// 作った応募書類（新しい順）
export async function getDocuments() {
  return getJson<DocumentItem[]>("/api/documents", []);
}

// 自己学習（登録順）
export async function getLearnings() {
  return getJson<LearningItem[]>("/api/learnings", []);
}

export async function getJobSamples() {
  return getJson<JobSample[]>("/api/jobs/samples", []);
}

// 希望条件（/preferences）。接続できなければ ok=false（画面で知らせる）
export async function getPreferences() {
  return getJson<Preferences>("/api/preferences", {
    desiredRoles: [], salaryMin: null, workStyles: [], locations: [], employmentTypes: [], notes: null,
  });
}

// 右上のアバター用。バックエンドに接続できなければ名前なし（null）として扱う
export async function getProfile() {
  return getJson<Profile>("/api/profile", { name: null });
}
