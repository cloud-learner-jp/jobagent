"use client";

import { Database, Loader2, AlertTriangle, FolderPlus, Wrench, ListChecks, Trophy, BookOpen } from "lucide-react";
import type { ChatMessage, SavedFact } from "@/lib/types";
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

function SavedChip({ fact }: { fact: SavedFact }) {
  const Icon = KIND_ICON[fact.kind];
  return (
    <div className="animate-rise flex items-center gap-2 rounded-lg border border-border bg-white/[0.02] px-2.5 py-1.5 text-xs">
      <Database className="size-3 text-muted-foreground" />
      <Icon className="size-3.5 text-muted-foreground" />
      <span className="text-muted-foreground">{KIND_LABEL[fact.kind]}</span>
      <span className="min-w-0 flex-1 truncate">{fact.label}</span>
      <ConfidenceBadge value={fact.confidence} />
    </div>
  );
}

export function ChatBubble({
  message,
  isLast,
  busy,
  onAnswer,
}: {
  message: ChatMessage;
  isLast: boolean;
  busy: boolean;
  onAnswer: (text: string) => void;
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
              <SavedChip key={i} fact={f} />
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
