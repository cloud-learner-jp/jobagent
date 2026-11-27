/**
 * リポジトリの解析結果の表示
 * - 作ったもの・主な機能・使った技術・実装したこと
 * - AI の使い方：プログラムが見つけた痕跡（確かな事実）と、その説明文を分けて出す
 */
import { Bot, GitCommitHorizontal, Lock, Sparkles, UserCheck, UserX } from "lucide-react";
import type { RepoAnalysis } from "@/lib/types";
import { Badge } from "@/components/ui/badge";

function List({ label, items }: { label: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div>
      <p className="text-[11px] font-medium text-muted-foreground">{label}</p>
      <ul className="mt-1 list-disc space-y-0.5 pl-5 text-xs">
        {items.map((x) => (
          <li key={x}>{x}</li>
        ))}
      </ul>
    </div>
  );
}

export function RepoAnalysisView({ a }: { a: RepoAnalysis }) {
  const ev = a.aiEvidence;
  const hasAi = ev.codingAgents.length > 0 || ev.agentFrameworks.length > 0;
  const mine = a.ownCommits !== 0; // 0件なら他の人のリポジトリ（本人が AI を使ったわけではない）
  return (
    <div className="space-y-3 rounded-lg border border-border bg-background/40 p-3">
      <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
        <span className="font-medium text-foreground">{a.fullName}</span>
        {a.private && (
          <Badge tone="warning">
            <Lock className="size-3" />
            非公開（書類に URL は載せません）
          </Badge>
        )}
        <span className="inline-flex items-center gap-1">
          <GitCommitHorizontal className="size-3" />
          コミット{a.commitCount}件{a.period && `・${a.period}`}
        </span>
      </div>

      {/* 本人のコミット：0件なら「読んで学習した」扱い（書類で「作った」と書かない） */}
      {a.ownCommits === 0 ? (
        <p className="flex items-start gap-1 rounded-lg border border-warning/30 bg-warning/10 px-2.5 py-1.5 text-[11px] text-warning">
          <UserX className="mt-0.5 size-3 shrink-0" />
          {a.authorship}。書類には「作った」ではなく「読んで学習した」と書きます
        </p>
      ) : (
        a.authorship && (
          <p className="flex items-center gap-1 text-[11px] text-muted-foreground">
            <UserCheck className="size-3" />
            {a.authorship}
          </p>
        )
      )}

      <p className="text-sm">{a.summary}</p>
      <List label="主な機能" items={a.features} />
      {a.technologies.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {a.technologies.map((t) => (
            <Badge key={t}>{t}</Badge>
          ))}
        </div>
      )}
      <List label="実装から読み取れること（身につけた技術・設計）" items={a.learned} />

      <div className="rounded-lg border border-primary/20 bg-primary/5 p-2.5">
        <p className="flex items-center gap-1 text-[11px] font-medium text-primary">
          <Sparkles className="size-3" />
          AI の使い方
        </p>
        {hasAi ? (
          <>
            {a.aiUsage && <p className="mt-1 text-xs">{a.aiUsage}</p>}
            <ul className="mt-1.5 space-y-1 text-[11px] text-muted-foreground">
              {ev.codingAgents.map((x) => (
                <li key={`c-${x.name}`} className="flex flex-wrap items-center gap-1">
                  <Bot className="size-3" />
                  {mine ? "AIコーディングエージェントを使用：" : "このリポジトリで使われているAIコーディングエージェント："}<span className="text-foreground">{x.name}</span>（{x.evidence.join("、")}）
                </li>
              ))}
              {ev.agentFrameworks.map((x) => (
                <li key={`f-${x.name}`} className="flex flex-wrap items-center gap-1">
                  <Sparkles className="size-3" />
                  {mine ? "AIエージェント・LLM を組み込み：" : "このリポジトリで使われているAI・LLM のライブラリ："}<span className="text-foreground">{x.name}</span>（{x.evidence.join("、")}）
                </li>
              ))}
            </ul>
            <p className="mt-1 text-[10px] text-muted-foreground">括弧の中は、プログラムがリポジトリの中で見つけた痕跡です</p>
          </>
        ) : (
          <p className="mt-1 text-xs text-muted-foreground">AI の痕跡は見つかりませんでした</p>
        )}
      </div>
    </div>
  );
}
