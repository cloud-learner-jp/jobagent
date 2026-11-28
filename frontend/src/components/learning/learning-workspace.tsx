"use client";

/**
 * 学習タブ（/learning）の本体
 * ------------------------------------------------------------
 * - 自己学習の一覧・追加・編集・削除
 * - 保存したら、まだ解析していない GitHub のリポジトリを順番に解析する（1件 10〜30秒）
 * - 解析の結果は、すぐ応募書類の「自己研鑽」の欄に使われる（実務経験とは別枠）
 */
import { useState } from "react";
import { ExternalLink, GraduationCap, Loader2, Pencil, Plus, RefreshCw, Trash2 } from "lucide-react";
import type { LearningItem, LearningLink } from "@/lib/types";
import { analyzeLearningLink, deleteLearning } from "@/lib/client-api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { LearningForm } from "./learning-form";
import { RepoAnalysisView } from "./repo-analysis";

export function LearningWorkspace({ initial, connected }: { initial: LearningItem[]; connected: boolean }) {
  const [items, setItems] = useState<LearningItem[]>(initial);
  const [adding, setAdding] = useState(initial.length === 0);
  const [editing, setEditing] = useState<number | null>(null);
  const [busyLinks, setBusyLinks] = useState<number[]>([]); // 解析中の URL の id
  const [error, setError] = useState<string | null>(null);

  const replace = (item: LearningItem) =>
    setItems((prev) => (prev.some((x) => x.id === item.id) ? prev.map((x) => (x.id === item.id ? item : x)) : [...prev, item]));

  async function analyze(learningId: number, link: LearningLink) {
    setBusyLinks((prev) => [...prev, link.id]);
    try {
      replace(await analyzeLearningLink(learningId, link.id));
    } catch (err) {
      // 失敗の理由はバックエンドにも残るが、ここでは画面の表示だけ先に変える
      const message = err instanceof Error ? err.message : "解析できませんでした";
      setItems((prev) =>
        prev.map((x) =>
          x.id !== learningId ? x : { ...x, links: x.links.map((l) => (l.id === link.id ? { ...l, analysisError: message } : l)) },
        ),
      );
    } finally {
      setBusyLinks((prev) => prev.filter((id) => id !== link.id));
    }
  }

  async function onSaved(item: LearningItem) {
    replace(item);
    setAdding(false);
    setEditing(null);
    // 【TypeScript基本】for...of の中で await すると、1件ずつ順番に実行される
    //   （forEach(async ...) だと全部が同時に始まり、終わるのを待てない。GitHub の API を一度に叩かないために順番にする）
    for (const link of item.links) {
      if (link.isGithub && !link.analysis && !link.analysisError) await analyze(item.id, link);
    }
  }

  async function remove(item: LearningItem) {
    if (!window.confirm(`「${item.title}」を削除しますか？（解析の結果も消えます）`)) return;
    try {
      await deleteLearning(item.id);
      setItems((prev) => prev.filter((x) => x.id !== item.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "削除できませんでした");
    }
  }

  return (
    <div className="space-y-4">
      {!connected && (
        <p className="rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
          バックエンドに接続できません。uvicorn が起動しているか確認してください
        </p>
      )}
      {error && <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">{error}</p>}

      {items.map((item) => (
        <Card key={item.id}>
          <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-2">
            <div className="min-w-0">
              <CardTitle className="flex items-center gap-2">
                <GraduationCap className="size-4 text-primary" />
                {item.title}
              </CardTitle>
              {item.period && <CardDescription className="mt-1">{item.period}</CardDescription>}
            </div>
            {editing !== item.id && (
              <div className="flex gap-1">
                <Button size="sm" variant="ghost" onClick={() => setEditing(item.id)}>
                  <Pencil />
                  編集
                </Button>
                <Button size="sm" variant="ghost" onClick={() => remove(item)}>
                  <Trash2 />
                  削除
                </Button>
              </div>
            )}
          </CardHeader>
          <CardContent className="space-y-3">
            {editing === item.id ? (
              <LearningForm initial={item} onSaved={onSaved} onCancel={() => setEditing(null)} />
            ) : (
              <>
                {item.whatBuilt && <p className="whitespace-pre-wrap text-sm">{item.whatBuilt}</p>}
                {item.links.map((link) => {
                  const busy = busyLinks.includes(link.id);
                  return (
                    <div key={link.id} className="space-y-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <a
                          href={link.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex min-w-0 items-center gap-1 break-all text-xs text-cyan hover:underline"
                        >
                          <ExternalLink className="size-3 shrink-0" />
                          {link.url}
                        </a>
                        {link.isGithub && (
                          <Button size="sm" variant="secondary" disabled={busy} onClick={() => analyze(item.id, link)}>
                            {busy ? <Loader2 className="animate-spin" /> : <RefreshCw />}
                            {busy ? "解析中…（10〜30秒）" : link.analysis ? "解析し直す" : "解析する"}
                          </Button>
                        )}
                      </div>
                      {link.analysisError && !busy && (
                        <p className="rounded-lg border border-danger/30 bg-danger/10 px-3 py-2 text-xs text-danger">
                          {link.analysisError}
                          {link.analysis && "（前回の解析結果を使っています）"}
                        </p>
                      )}
                      {link.analysis && <RepoAnalysisView a={link.analysis} />}
                    </div>
                  );
                })}
              </>
            )}
          </CardContent>
        </Card>
      ))}

      {adding ? (
        <Card>
          <CardHeader>
            <CardTitle>自己学習を追加</CardTitle>
            <CardDescription className="mt-1">実務経験とは別枠で、書類の「自己研鑽（個人での学習・開発）」の欄に使います</CardDescription>
          </CardHeader>
          <CardContent>
            <LearningForm onSaved={onSaved} onCancel={items.length ? () => setAdding(false) : undefined} />
          </CardContent>
        </Card>
      ) : (
        <Button variant="primary" onClick={() => setAdding(true)}>
          <Plus />
          自己学習を追加
        </Button>
      )}
    </div>
  );
}
