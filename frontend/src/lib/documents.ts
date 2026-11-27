/**
 * 応募書類の種類と、コピー用のテキストの組み立て（画面のあちこちで使うので1か所にまとめる）
 */
import type { DocKind, DocumentItem } from "./types";

// 【TypeScript基本】Record<K, V>：K のすべての名前に V を1つずつ持つ辞書。種類を足し忘れると型エラーになる
export const DOC_KINDS: Record<DocKind, { label: string; description: string; needsJob: boolean }> = {
  pr_motivation: {
    label: "自己PR＋志望動機",
    description: "求人ごとに作る。求人の必須・歓迎の条件に合う強みを絞って書く",
    needsJob: true,
  },
  resume_apply: {
    label: "職務経歴書（応募用）",
    description: "書類選考向け。短く、魅力的に（A4 1〜2枚）",
    needsJob: false,
  },
  resume_interview: {
    label: "職務経歴書（面談用）",
    description: "面談で説明する詳しい版。希望職種に関係する経歴を厚く、関係しない経歴は簡潔に",
    needsJob: false,
  },
};

export const DOC_KIND_ORDER: DocKind[] = ["pr_motivation", "resume_apply", "resume_interview"];

/** 書類をコピー用のテキストにする。プロジェクトの見出しは箇条書き、それ以外は段落 */
export function sectionToText(section: DocumentItem["sections"][number]): string {
  const body = section.project
    ? section.sentences.map((s) => `・${s.text}`).join("\n")
    : section.sentences.map((s) => s.text).join("");
  return `【${section.heading}】\n${body}`;
}

export function documentToText(doc: DocumentItem): string {
  return doc.sections.map(sectionToText).join("\n\n");
}
