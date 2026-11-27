"use client";

import { FolderOpen, ListChecks, Wrench, Trophy, CalendarRange, Users, Database } from "lucide-react";
import type { Confidence, FactProject } from "@/lib/types";
import { ConfidenceBadge } from "@/components/confidence-badge";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

function Row({ children, confidence, highlight }: { children: React.ReactNode; confidence: Confidence; highlight: boolean }) {
  return (
    <li
      className={cn(
        "flex items-start justify-between gap-2 rounded-md px-1.5 py-1 text-xs transition-colors duration-1000",
        highlight && "bg-primary/15",
      )}
    >
      <span className="min-w-0 text-foreground/85">{children}</span>
      <ConfidenceBadge value={confidence} compact />
    </li>
  );
}

function Section({ icon: Icon, title, children }: { icon: typeof ListChecks; title: string; children: React.ReactNode }) {
  return (
    <div>
      <p className="mb-1 flex items-center gap-1.5 text-[11px] text-muted-foreground">
        <Icon className="size-3" />
        {title}
      </p>
      <ul className="space-y-0.5">{children}</ul>
    </div>
  );
}

// 右側：インタビューで記録された経歴がリアルタイムに増えていくパネル
export function FactPanel({ projects, highlight }: { projects: FactProject[]; highlight: Set<string> }) {
  const counts = projects.reduce(
    (acc, p) => {
      for (const x of [...p.tasks, ...p.tools, ...p.achievements]) acc[x.confidence]++;
      return acc;
    },
    { confirmed: 0, recalled: 0, estimated: 0 } as Record<Confidence, number>,
  );

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-border px-5 py-4">
        <div className="flex items-center gap-2">
          <Database className="size-4 text-primary" />
          <h2 className="text-sm font-medium">経歴ファクトDB</h2>
        </div>
        <div className="flex items-center gap-1.5">
          <ConfidenceBadge value="confirmed" className="gap-1" />
          <span className="font-mono text-[11px]">{counts.confirmed}</span>
          <ConfidenceBadge value="recalled" />
          <span className="font-mono text-[11px]">{counts.recalled}</span>
          <ConfidenceBadge value="estimated" />
          <span className="font-mono text-[11px]">{counts.estimated}</span>
        </div>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {projects.length === 0 && (
          <div className="grid place-items-center gap-2 py-16 text-center">
            <FolderOpen className="size-8 text-muted-foreground/40" />
            <p className="text-xs text-muted-foreground">
              まだ記録はありません。
              <br />
              答えるたびに、ここに経歴が積み上がっていきます。
            </p>
          </div>
        )}

        {projects.map((p) => (
          <div
            key={p.id}
            className={cn(
              "animate-rise rounded-xl border bg-white/[0.02] p-3.5 transition-colors duration-1000",
              highlight.has(`project:${p.id}`) ? "border-primary/50" : "border-border",
            )}
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="font-mono text-[10px] text-muted-foreground">{p.id}</p>
                <p className="mt-0.5 text-sm font-medium leading-snug">{p.title}</p>
              </div>
              <ConfidenceBadge value={p.confidence} compact />
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-muted-foreground">
              {p.employmentType && (
                <span className="inline-flex items-center gap-1">
                  <Badge>{p.employmentType}</Badge>
                  {/* 項目ごとのラベルがあるときだけ（全体と違うときだけ）出す */}
                  {p.fieldLabels.employmentType && <ConfidenceBadge value={p.fieldLabels.employmentType.confidence} compact />}
                </span>
              )}
              {p.startYm && (
                <span className="inline-flex items-center gap-1">
                  <CalendarRange className="size-3" />
                  {p.startYm} 〜 {p.endYm ?? ""}
                  <ConfidenceBadge value={p.periodConfidence} compact />
                </span>
              )}
              {p.teamSize && (
                <span className="inline-flex items-center gap-1">
                  <Users className="size-3" />
                  {p.fieldLabels.teamSize?.approximate ? `約${p.teamSize}名` : `${p.teamSize}名`}
                  {p.fieldLabels.teamSize && p.fieldLabels.teamSize.confidence !== p.confidence && (
                    <ConfidenceBadge value={p.fieldLabels.teamSize.confidence} compact />
                  )}
                </span>
              )}
            </div>

            <div className="mt-3 space-y-2.5">
              {p.tasks.length > 0 && (
                <Section icon={ListChecks} title="作業">
                  {p.tasks.map((t) => (
                    <Row key={t.id} confidence={t.confidence} highlight={highlight.has(`task:${t.description}`)}>
                      {t.description}
                      {(t.ownership || t.initiative) && (
                        <span className="ml-1 text-muted-foreground">
                          （{[t.ownership, t.initiative].filter(Boolean).join("・")}）
                        </span>
                      )}
                    </Row>
                  ))}
                </Section>
              )}
              {p.tools.length > 0 && (
                <Section icon={Wrench} title="ツール">
                  {p.tools.map((t) => (
                    <Row key={t.name} confidence={t.confidence} highlight={highlight.has(`tool:${t.name}`)}>
                      {t.name}
                      {t.depth && <span className="ml-1 text-muted-foreground">（{t.depth}）</span>}
                    </Row>
                  ))}
                </Section>
              )}
              {p.achievements.length > 0 && (
                <Section icon={Trophy} title="成果">
                  {p.achievements.map((a) => (
                    <Row key={a.id} confidence={a.confidence} highlight={highlight.has(`achievement:${a.id}`)}>
                      {a.description}
                      {a.metricValue && (
                        <span className="ml-1 font-mono text-cyan">
                          {a.metricValue}
                          {a.isEstimate && <span className="ml-0.5 text-[10px] text-muted-foreground">概算</span>}
                        </span>
                      )}
                    </Row>
                  ))}
                </Section>
              )}
            </div>
          </div>
        ))}
      </div>

      <p className="border-t border-border px-5 py-3 text-[11px] leading-relaxed text-muted-foreground">
        <span className="text-warning">推定</span> の項目は書類には使われず、面談で「曖昧です」と伝える対象になります。
      </p>
    </div>
  );
}
