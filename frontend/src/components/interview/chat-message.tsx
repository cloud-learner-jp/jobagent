"use client";

import { useState } from "react";
import { Database, Loader2, AlertTriangle, FolderPlus, Wrench, ListChecks, Trophy, BookOpen, PencilLine, RefreshCw } from "lucide-react";
import type { ChatMessage, Confidence, SavedFact } from "@/lib/types";
import { relabelFact } from "@/lib/client-api";
import { ConfidenceBadge } from "@/components/confidence-badge";
import { ChoiceChips } from "./choice-chips";
import { cn } from "@/lib/utils";
import { AgentAvatar } from "@/components/avatar/agent-avatar";

const TOOL_LABEL: Record<string, string> = {
  list_projects: "経歴DBを確認しています",
  save_project: "プロジェクトを記録しています",
  save_task: "作業を記録しています",
  update_task: "作業を更新しています",
  save_tool_usage: "ツールを記録しています",
  save_achievement: "成果を記録しています",
  save_episode: "エピソードを記録しています",
  offer_choices: "思い出すヒントを考えています",
};

const KIND_ICON = {
  project: FolderPlus,
  task: ListChecks,
  tool: Wrench,
  achievement: Trophy,
  episode: BookOpen,
} satisfies Record<SavedFact["kind"], unknown>;

const KIND_LABEL: Record<SavedFact["kind"], string> = {
  project: "プロジェクト",
  task: "作業",
  tool: "ツール",
  achievement: "成果",
  episode: "エピソード",
};

const CONF_OPTIONS: Confidence[] = ["confirmed", "recalled", "estimated"];
const CONF_HINT: Record<Confidence, string> = {
  confirmed: "はっきり覚えている・資料で確かめた",
  recalled: "選択肢やヒントを見て思い出した",
  estimated: "たぶん（書類には使いません）",
};
// 【TypeScript基本】NonNullable<T>：T から null / undefined を外した型。
// relabeled は null のこともあるので、外してから中の field（"confidence" | "source" | ...）の型を取り出す
const FIELD_LABEL: Record<NonNullable<SavedFact["relabeled"]>["field"], string> = {
  confidence: "確からしさ",
  source: "情報源",
  period_confidence: "期間の確からしさ",
};

/**
 * 保存した事実のチップ。ラベルが合っていなければ、本人がその場で直せる（AI を通さない）
 * - AI が決まっていない値で断られ、選び直したときは、その旨を目立つように出す
 */
function SavedChip({
  fact,
  sessionId,
  onRelabeled,
}: {
  fact: SavedFact;
  sessionId?: string | null;
  onRelabeled?: () => void;
}) {
  const Icon = KIND_ICON[fact.kind];
  // 【TypeScript基本】useState の初期値に props を使う：最初の1回だけ使われる。
  // 直したあとはこの部品の中の値（confidence）を表示し、親の一覧（messages）は書き換えない
  const [confidence, setConfidence] = useState<Confidence | null>(fact.confidence);
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fixed, setFixed] = useState(Boolean(fact.reviewed)); // 本人が直した（または確かめた）
  const canEdit = Boolean(fact.entityId);
  const r = fact.relabeled;

  async function choose(c: Confidence) {
    if (!fact.entityId) return;
    if (c === confidence) {
      // 同じラベルを選んだ＝「これで合っている」と確かめた
      setEditing(false);
      setFixed(true);
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const res = await relabelFact(fact.kind, fact.entityId, c, sessionId);
      setConfidence(res.confidence);
      setEditing(false);
      setFixed(true);
      onRelabeled?.();
    } catch (e) {
      setError(e instanceof Error ? e.message : "ラベルを直せませんでした");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      className={cn(
        "animate-rise rounded-lg border bg-white/[0.02] px-2.5 py-1.5 text-xs",
        r && !fixed ? "border-warning/40" : "border-border",
      )}
    >
      <div className="flex items-center gap-2">
        <Database className="size-3 text-muted-foreground" />
        <Icon className="size-3.5 text-muted-foreground" />
        <span className="text-muted-foreground">{KIND_LABEL[fact.kind]}</span>
        <span className="min-w-0 flex-1 truncate">{fact.label}</span>
        <ConfidenceBadge value={confidence} />
        {canEdit && (
          <button
            type="button"
            onClick={() => setEditing((v) => !v)}
            className="inline-flex shrink-0 items-center gap-0.5 rounded px-1 py-0.5 text-[10px] text-muted-foreground hover:bg-white/5 hover:text-foreground"
            aria-expanded={editing}
            title="ラベルが合っていなければ直せます"
          >
            <PencilLine className="size-3" />
            直す
          </button>
        )}
      </div>

      {/* AI がラベルを選び直したこと（本人が確かめるまで目立たせる） */}
      {r && (
        <p className={cn("mt-1 flex items-start gap-1 text-[11px]", fixed ? "text-muted-foreground" : "text-warning")}>
          <RefreshCw className="mt-0.5 size-3 shrink-0" />
          <span>
            {r.reason === "ai_suggested" ? (
              <>
                選択肢から選んだ回答なので、AI が付けた「確定」ではなく「{r.savedLabel || r.saved}」で保存しました。
                はっきり覚えていれば「直す」で確定にできます。
              </>
            ) : (
              <>
                AI が{FIELD_LABEL[r.field]}を選び直しました（最初の値「{r.rejected}」は決まっていない値のため保存せず、
                「{r.savedLabel || r.saved}」で保存）。
              </>
            )}
            {fixed ? "確認済み" : "合っているか確かめてください"}
          </span>
        </p>
      )}

      {editing && (
        <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
          {CONF_OPTIONS.map((c) => (
            <button
              key={c}
              type="button"
              disabled={saving}
              onClick={() => void choose(c)}
              title={CONF_HINT[c]}
              className={cn(
                "inline-flex items-center gap-1 rounded-md border px-1.5 py-1 disabled:opacity-50",
                c === confidence ? "border-primary/50 bg-primary/10" : "border-border hover:bg-white/5",
              )}
            >
              <ConfidenceBadge value={c} />
              <span className="text-[10px] text-muted-foreground">{CONF_HINT[c]}</span>
            </button>
          ))}
          {saving && <Loader2 className="size-3 animate-spin text-muted-foreground" />}
        </div>
      )}
      {error && <p className="mt-1 text-[11px] text-danger">{error}</p>}
    </div>
  );
}

export function ChatBubble({
  message,
  isLast,
  busy,
  onAnswer,
  sessionId,
  onRelabeled,
}: {
  message: ChatMessage;
  isLast: boolean;
  busy: boolean;
  onAnswer: (text: string) => void;
  sessionId?: string | null;
  onRelabeled?: () => void;
}) {
  // ユーザーの発言
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[80%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-primary/90 px-4 py-2.5 text-sm text-primary-foreground">
          {message.text}
        </div>
      </div>
    );
  }

  // エージェントの発言
  const thinking = message.streaming && !message.text && !message.activeTool;
  return (
    <div className="flex gap-3">
      {/* 発言ごとの小さなアバター（表情は通常のまま。動く表情はヘッダーの大きいアバターで見せる） */}
      <AgentAvatar agent="interviewer" size={32} />
      <div className="min-w-0 flex-1 space-y-2">
        {(message.text || thinking) && (
          <div className="whitespace-pre-wrap text-sm leading-relaxed text-foreground/90">
            {message.text}
            {message.streaming && (
              <span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-pulse rounded-sm bg-primary" />
            )}
          </div>
        )}

        {message.saved.length > 0 && (
          <div className="space-y-1.5">
            {message.saved.map((f, i) => (
              <SavedChip key={i} fact={f} sessionId={sessionId} onRelabeled={onRelabeled} />
            ))}
          </div>
        )}

        {message.streaming && message.activeTool && (
          <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <Loader2 className="size-3 animate-spin" />
            {TOOL_LABEL[message.activeTool] ?? message.activeTool}
          </p>
        )}

        {message.streaming && message.continuing && (
          <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
            <Loader2 className="size-3 animate-spin" />
            応答が長くなったため、続きを生成しています（{message.continuing.attempt}/
            {message.continuing.maxAttempts}）
          </p>
        )}

        {message.error && (
          <p className="flex items-start gap-1.5 rounded-lg border border-danger/30 bg-danger/10 px-2.5 py-1.5 text-xs text-danger">
            <AlertTriangle className="mt-0.5 size-3.5 shrink-0" />
            {message.error}
          </p>
        )}

        {/* 選択肢は最新のメッセージにだけ出す（古い質問には答えられないように） */}
        {message.choices && isLast && (
          <ChoiceChips
            prompt={message.choices}
            disabled={busy}
            onSubmit={onAnswer}
            // 本文に質問が書かれていなければ、ボタンの上に質問を出す（何を聞かれたか分かるように）
            showQuestion={!message.text.includes(message.choices.question.trim())}
          />
        )}
        {message.choices && !isLast && (
          <p className={cn("text-[11px] text-muted-foreground")}>選択肢：{message.choices.options.join(" / ")}</p>
        )}
      </div>
    </div>
  );
}
