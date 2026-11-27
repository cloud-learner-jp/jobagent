"use client";

/**
 * 書類の作成フォーム
 * ------------------------------------------------------------
 * 書類の種類・求人・詳しく書く職種・企業の公式サイト（または本文の貼り付け）を選んで「作成する」。
 * 企業の公式サイトは「入力したページ1枚だけ」読む。求人サイトの URL は使えない（バックエンドで断る）。
 */
import { useState } from "react";
import { ClipboardPaste, Globe, Wand2 } from "lucide-react";
import type { CreateDocumentInput, DocKind, JobItem, LlmProvider } from "@/lib/types";
import { DOC_KINDS, DOC_KIND_ORDER } from "@/lib/documents";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

const inputClass =
  "w-full rounded-lg border border-border-strong bg-card/60 px-2.5 py-1.5 text-xs outline-none placeholder:text-muted-foreground/60 focus:border-primary/50 disabled:opacity-60";

type Props = {
  jobs: JobItem[];
  desiredRoles: string[];
  provider: LlmProvider;
  busy: boolean;
  initialKind: DocKind;
  initialJobId: string | null;
  onSubmit: (input: CreateDocumentInput) => void;
};

export function DocumentForm({ jobs, desiredRoles, provider, busy, initialKind, initialJobId, onSubmit }: Props) {
  const [kind, setKind] = useState<DocKind>(initialKind);
  const [jobId, setJobId] = useState<string>(initialJobId ?? "");
  const [role, setRole] = useState("");
  const [url, setUrl] = useState("");
  const [pasting, setPasting] = useState(false);
  const [companyText, setCompanyText] = useState("");

  const needsJob = DOC_KINDS[kind].needsJob;
  const canSubmit = !busy && (!needsJob || jobId !== "");

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!canSubmit) return;
    // 本文を貼り付けたときは、そちらを優先する（URL は送らない）
    const text = pasting ? companyText.trim() : "";
    onSubmit({
      kind,
      jobId: jobId || null,
      targetRole: role.trim() || null,
      companyUrl: text ? null : url.trim() || null,
      companyText: text || null,
    });
  };

  return (
    <Card>
      <CardHeader>
        <div>
          <div className="flex items-center gap-2">
            <Wand2 className="size-4 text-primary" />
            <CardTitle>書類を作る</CardTitle>
          </div>
          <CardDescription className="mt-1">
            ④書く → ⑤裏を取る → ⑤&apos;人事が突き返す、を最大3往復。経歴DBの「書類に使える事実」だけで書きます
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-4">
          {/* 書類の種類 */}
          <fieldset className="space-y-1.5" disabled={busy}>
            <legend className="mb-1 text-[11px] font-medium text-muted-foreground">書類の種類</legend>
            {DOC_KIND_ORDER.map((k) => (
              <label
                key={k}
                className={cn(
                  "flex cursor-pointer gap-2 rounded-lg border px-2.5 py-2 text-xs transition-colors",
                  kind === k ? "border-primary/50 bg-primary/10" : "border-border-strong hover:bg-white/[0.03]",
                )}
              >
                <input type="radio" name="kind" value={k} checked={kind === k} onChange={() => setKind(k)} className="mt-0.5 accent-[var(--primary)]" />
                <span>
                  <span className="font-medium">{DOC_KINDS[k].label}</span>
                  <span className="mt-0.5 block text-[11px] text-muted-foreground">{DOC_KINDS[k].description}</span>
                </span>
              </label>
            ))}
          </fieldset>

          {/* 求人 */}
          <div className="space-y-1">
            <label htmlFor="doc-job" className="text-[11px] font-medium text-muted-foreground">
              応募先の求人{needsJob ? "（必須）" : "（任意。選ぶとその求人に合わせて書く）"}
            </label>
            <select id="doc-job" value={jobId} disabled={busy} onChange={(e) => setJobId(e.target.value)} className={inputClass}>
              <option value="">{needsJob ? "求人を選んでください" : "選ばない"}</option>
              {jobs.map((j) => (
                <option key={j.id} value={j.id}>
                  {j.id} {j.title}（{j.company}）
                </option>
              ))}
            </select>
            {needsJob && jobs.length === 0 && (
              <p className="text-[11px] text-warning">求人がありません。先に「求人採点」で求人を登録してください</p>
            )}
          </div>

          {/* 詳しく書く職種 */}
          <div className="space-y-1">
            <label htmlFor="doc-role" className="text-[11px] font-medium text-muted-foreground">
              詳しく書く職種（空欄なら希望条件の希望職種）
            </label>
            <input
              id="doc-role"
              value={role}
              disabled={busy}
              maxLength={200}
              onChange={(e) => setRole(e.target.value)}
              placeholder={desiredRoles.length ? desiredRoles.join("・") : "例：AWS運用エンジニア（希望条件に未登録）"}
              className={inputClass}
            />
          </div>

          {/* 企業の公式サイト */}
          <div className="space-y-1.5">
            <label htmlFor="doc-url" className="flex items-center gap-1 text-[11px] font-medium text-muted-foreground">
              <Globe className="size-3" />
              企業の公式サイト（任意。求める人物像に合わせて書く）
            </label>
            {!pasting ? (
              <input
                id="doc-url"
                type="url"
                value={url}
                disabled={busy}
                maxLength={500}
                onChange={(e) => setUrl(e.target.value)}
                placeholder="https://www.example.co.jp/recruit/"
                className={inputClass}
              />
            ) : (
              <textarea
                value={companyText}
                disabled={busy}
                rows={5}
                maxLength={30000}
                onChange={(e) => setCompanyText(e.target.value)}
                placeholder="企業の採用ページ・会社紹介などの本文を貼り付けてください"
                className={cn(inputClass, "resize-y")}
                aria-label="企業の情報の本文"
              />
            )}
            <div className="flex flex-wrap items-center justify-between gap-1">
              <p className="text-[10px] leading-snug text-muted-foreground">
                入力したページ1枚だけを読みます（リンクはたどりません）。求人サイトの URL は使えません
              </p>
              <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={() => setPasting((v) => !v)}>
                <ClipboardPaste />
                {pasting ? "URL で指定する" : "本文を貼り付ける"}
              </Button>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
            <span className="text-[10px] text-muted-foreground">
              {provider === "demo"
                ? "デモモード（台本で掛け合いを再現）"
                : "Claude を最大10回呼び出します（企業研究1回＋掛け合い最大9回）"}
            </span>
            <Button type="submit" variant="primary" disabled={!canSubmit}>
              <Wand2 />
              作成する
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
