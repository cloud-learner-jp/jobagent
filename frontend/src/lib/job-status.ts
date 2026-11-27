// 求人の状態の表示名と色（ダッシュボードの求人カードと /jobs で共通）
import type { JobPosting } from "./types";

export const JOB_STATUS_LABEL: Record<
  JobPosting["status"],
  { text: string; tone: "primary" | "warning" | "neutral" | "success" }
> = {
  new: { text: "新着", tone: "primary" },
  reviewing: { text: "検討中", tone: "neutral" },
  drafting: { text: "書類作成中", tone: "warning" },
  applied: { text: "応募済み", tone: "success" },
};

// 【TypeScript基本】Object.keys の戻り値は string[] になるので、as で「状態の配列」と教える
export const JOB_STATUSES = Object.keys(JOB_STATUS_LABEL) as JobPosting["status"][];
