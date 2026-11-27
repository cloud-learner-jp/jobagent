"use client";

/**
 * 自己学習の入力フォーム（新しく作る・直す で共通）
 * ------------------------------------------------------------
 * - タイトル・時期・内容・URL（複数）
 * - URL は GitHub のリポジトリなら、保存後に中身を読んで解析する（それ以外はリンクとして登録するだけ）
 */
import { useState } from "react";
import { Plus, Save, X } from "lucide-react";
import type { LearningInput, LearningItem } from "@/lib/types";
import { saveLearning } from "@/lib/client-api";
import { Button } from "@/components/ui/button";

const MAX_URLS = 10;
const inputClass =
  "h-9 w-full rounded-lg border border-border-strong bg-card/60 px-3 text-sm outline-none focus:border-primary/50";

export function LearningForm({
  initial,
  onSaved,
  onCancel,
}: {
  initial?: LearningItem; // 無ければ新しく作る
  onSaved: (item: LearningItem) => void;
  onCancel?: () => void;
}) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [period, setPeriod] = useState(initial?.period ?? "");
  const [whatBuilt, setWhatBuilt] = useState(initial?.whatBuilt ?? "");
  // 入力欄は最低1つ出しておく
  const [urls, setUrls] = useState<string[]>(initial?.links.length ? initial.links.map((l) => l.url) : [""]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // 【TypeScript基本】配列の i 番目だけを差し替える：元の配列は書き換えず、map で新しい配列を作って set する
  //   （React は「新しい配列になった」ことで変更に気づく。urls[i] = v と直接書き換えると画面が更新されない）
  const setUrl = (i: number, v: string) => setUrls((prev) => prev.map((u, j) => (j === i ? v : u)));
  const removeUrl = (i: number) => setUrls((prev) => (prev.length === 1 ? [""] : prev.filter((_, j) => j !== i)));

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    const input: LearningInput = {
      title: title.trim(),
      whatBuilt: whatBuilt.trim() || null,
      period: period.trim() || null,
      urls: urls.map((u) => u.trim()).filter(Boolean),
    };
    try {
      onSaved(await saveLearning(initial?.id ?? null, input));
      if (!initial) {
        setTitle("");
        setPeriod("");
        setWhatBuilt("");
        setUrls([""]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存できませんでした");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-[1fr_12rem]">
        <label className="space-y-1.5">
          <span className="text-xs font-medium">タイトル（必須）</span>
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            maxLength={200}
            required
            placeholder="例：AIエージェントの個人開発"
            className={inputClass}
          />
        </label>
        <label className="space-y-1.5">
          <span className="text-xs font-medium">時期</span>
          <input
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            maxLength={50}
            placeholder="例：2026-09〜現在"
            className={inputClass}
          />
        </label>
      </div>

      <label className="block space-y-1.5">
        <span className="text-xs font-medium">内容（何を学び、何を作ったか）</span>
        <textarea
          value={whatBuilt}
          onChange={(e) => setWhatBuilt(e.target.value)}
          maxLength={4000}
          rows={3}
          placeholder="例：転職活動を手伝うアプリを、Claude Code を使いながら個人で開発"
          className="w-full rounded-lg border border-border-strong bg-card/60 px-3 py-2 text-sm outline-none focus:border-primary/50"
        />
      </label>

      <fieldset className="space-y-2">
        <legend className="text-xs font-medium">URL（GitHub・ブログ・記事など。{MAX_URLS}件まで）</legend>
        <p className="text-[11px] text-muted-foreground">
          GitHub のリポジトリは、保存すると中身を読んで「何を作り・何を身につけたか・AI をどう使ったか」を解析し、書類の自己研鑽の欄に使います。
          非公開のリポジトリは backend/.env の GITHUB_TOKEN が必要です。
        </p>
        {urls.map((u, i) => (
          <div key={i} className="flex gap-2">
            <input
              value={u}
              onChange={(e) => setUrl(i, e.target.value)}
              type="url"
              inputMode="url"
              placeholder="https://github.com/your-name/your-repo"
              aria-label={`URL ${i + 1}`}
              className={inputClass}
            />
            <Button type="button" size="icon" variant="ghost" onClick={() => removeUrl(i)} aria-label={`URL ${i + 1} を外す`}>
              <X />
            </Button>
          </div>
        ))}
        {urls.length < MAX_URLS && (
          <Button type="button" size="sm" variant="secondary" onClick={() => setUrls((prev) => [...prev, ""])}>
            <Plus />
            URL を追加
          </Button>
        )}
      </fieldset>

      {error && <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p>}

      <div className="flex justify-end gap-2">
        {onCancel && (
          <Button type="button" variant="ghost" onClick={onCancel} disabled={saving}>
            キャンセル
          </Button>
        )}
        <Button type="submit" variant="primary" disabled={saving || !title.trim()}>
          <Save />
          {saving ? "保存中…" : "保存"}
        </Button>
      </div>
    </form>
  );
}
