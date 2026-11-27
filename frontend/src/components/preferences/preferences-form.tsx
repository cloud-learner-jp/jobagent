"use client";

/**
 * 希望条件の入力（/preferences）
 * ------------------------------------------------------------
 * ③マッチング担当が、求人の採点（最大20点分）に使う。応募書類には使わない。
 * 保存しても、すでに採点した求人の点数は変わらない（/jobs の「採点し直す」で反映）。
 */
import { useState } from "react";
import Link from "next/link";
import { Check, Save } from "lucide-react";
import { EMPLOYMENT_PREFS, WORK_STYLES, type Preferences } from "@/lib/types";
import { savePreferences } from "@/lib/client-api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { TagInput } from "./tag-input";

// 【TypeScript基本】ジェネリクスで「どの選択肢の配列でも」使える、複数選択のチェックボックス
function CheckGroup<T extends string>({
  options,
  values,
  onChange,
  label,
}: {
  options: readonly T[];
  values: T[];
  onChange: (v: T[]) => void;
  label: string;
}) {
  return (
    <div role="group" aria-label={label} className="flex flex-wrap gap-2">
      {options.map((o) => {
        const on = values.includes(o);
        return (
          <button
            key={o}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(on ? values.filter((v) => v !== o) : [...values, o])}
            className={cn(
              "inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 text-xs transition-colors",
              on ? "border-primary bg-primary/15 text-primary" : "border-border-strong text-muted-foreground hover:text-foreground",
            )}
          >
            {on && <Check className="size-3" />}
            {o}
          </button>
        );
      })}
    </div>
  );
}

function Field({ label, hint, htmlFor, children }: { label: string; hint?: string; htmlFor?: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1.5">
      <label htmlFor={htmlFor} className="text-xs font-medium">
        {label}
      </label>
      {children}
      {hint && <p className="text-[11px] text-muted-foreground">{hint}</p>}
    </div>
  );
}

export function PreferencesForm({ initial, connected }: { initial: Preferences; connected: boolean }) {
  const [prefs, setPrefs] = useState<Preferences>(initial);
  const [salary, setSalary] = useState(initial.salaryMin?.toString() ?? "");
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  // 【TypeScript基本】keyof と ジェネリクス：「Preferences のどの項目でも、その項目の型の値で」更新できる関数
  const set = <K extends keyof Preferences>(key: K, value: Preferences[K]) => {
    setPrefs((p) => ({ ...p, [key]: value }));
    setMessage(null);
  };

  const save = async () => {
    const n = salary.trim() === "" ? null : Number(salary);
    if (n !== null && (!Number.isInteger(n) || n <= 0 || n >= 10000)) {
      setMessage({ ok: false, text: "年収の下限は、1〜9999 の整数（万円）で入力してください" });
      return;
    }
    setSaving(true);
    try {
      const saved = await savePreferences({ ...prefs, salaryMin: n, notes: prefs.notes?.trim() || null });
      setPrefs(saved);
      setSalary(saved.salaryMin?.toString() ?? "");
      setMessage({ ok: true, text: "保存しました" });
    } catch (e) {
      setMessage({ ok: false, text: e instanceof Error ? e.message : String(e) });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card>
      <CardHeader>
        <div>
          <CardTitle>希望条件</CardTitle>
          <CardDescription className="mt-1">
            求人の採点（100点中20点分）に使います。応募書類には使いません。空のままでも大丈夫です（その場合は20点中10点で採点します）
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent className="space-y-5">
        {!connected && (
          <p className="rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
            バックエンドに接続できないため、保存できません
          </p>
        )}

        <Field label="希望職種" htmlFor="roles" hint="Enter で追加。例：AWSクラウドエンジニア、SRE。先頭の職種がダッシュボードの「目標」に出ます">
          <TagInput id="roles" values={prefs.desiredRoles} onChange={(v) => set("desiredRoles", v)} placeholder="職種を入れて Enter" />
        </Field>

        <Field label="年収の下限（万円）" htmlFor="salary" hint="求人の年収の上限がこれに届かなければ、希望条件に合わない点として表示します">
          <div className="flex items-center gap-2">
            <input
              id="salary"
              inputMode="numeric"
              value={salary}
              onChange={(e) => {
                setSalary(e.target.value.replace(/[^\d]/g, ""));
                setMessage(null);
              }}
              placeholder="例：600"
              className="h-9 w-32 rounded-lg border border-border-strong bg-card/60 px-3 text-sm outline-none focus:border-primary/50"
            />
            <span className="text-xs text-muted-foreground">万円以上</span>
          </div>
        </Field>

        <Field label="受け入れられる働き方（複数可）">
          <CheckGroup label="働き方" options={WORK_STYLES} values={prefs.workStyles} onChange={(v) => set("workStyles", v)} />
        </Field>

        <Field label="希望勤務地" htmlFor="locations" hint="Enter で追加。例：東京、神奈川。フルリモートの求人では見ません">
          <TagInput id="locations" values={prefs.locations} onChange={(v) => set("locations", v)} placeholder="地名を入れて Enter" />
        </Field>

        <Field label="希望の雇用形態（複数可）">
          <CheckGroup label="雇用形態" options={EMPLOYMENT_PREFS} values={prefs.employmentTypes} onChange={(v) => set("employmentTypes", v)} />
        </Field>

        <Field label="重視すること・避けたいこと" htmlFor="notes" hint="自由に書いてください。例：夜勤は避けたい、教育体制を重視（Claude での採点で参考にします）">
          <textarea
            id="notes"
            value={prefs.notes ?? ""}
            onChange={(e) => set("notes", e.target.value)}
            maxLength={500}
            rows={3}
            className="w-full resize-y rounded-lg border border-border-strong bg-card/60 p-3 text-sm outline-none focus:border-primary/50"
          />
        </Field>

        <div className="flex flex-wrap items-center gap-3 border-t border-border pt-4">
          <Button variant="primary" onClick={save} disabled={saving || !connected}>
            <Save />
            {saving ? "保存中…" : "保存する"}
          </Button>
          {message && (
            <p role="status" className={cn("text-xs", message.ok ? "text-success" : "text-danger")}>
              {message.text}
              {message.ok && (
                <>
                  。すでに採点した求人は、
                  <Link href="/jobs" className="text-primary underline-offset-2 hover:underline">求人採点</Link>
                  の「採点し直す」で反映されます
                </>
              )}
            </p>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
