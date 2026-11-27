"use client";

/**
 * 仕上がった書類の表示
 * ------------------------------------------------------------
 * - 見出しごとに文を表示。「根拠を表示」で、文ごとに根拠の事実（参照ID・説明）のチップを出す
 * - 全文コピー・見出しごとのコピー（応募フォームに貼り付ける用）
 * - Word・PDF のダウンロード（根拠の参照IDは入らない。提出用）
 * - 根拠が無い・誇張で外した文の数を出す（外した文そのものは仕上がりに残さない）
 */
import { useState } from "react";
import { Check, Copy, Download, Eye, EyeOff, FileText, ShieldCheck } from "lucide-react";
import type { DocumentItem, FactRef } from "@/lib/types";
import { DOC_KINDS, documentToText, sectionToText } from "@/lib/documents";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

const KIND_TONE: Record<FactRef["kind"], "primary" | "success" | "warning" | "neutral"> = {
  usable: "primary",
  learning: "success",
  vague: "warning",
  job: "neutral",
  company: "neutral",
};

export function DocumentView({ doc }: { doc: DocumentItem }) {
  const [showFacts, setShowFacts] = useState(false);

  if (doc.status === "failed") {
    return (
      <Card>
        <CardContent className="py-6 text-xs text-danger">
          {doc.id} の作成に失敗しました：{doc.error ?? "原因不明"}
        </CardContent>
      </Card>
    );
  }
  if (doc.status === "drafting") {
    return (
      <Card>
        <CardContent className="py-6 text-xs text-muted-foreground">
          {doc.id} はまだ作成中です（または途中で止まりました）。少し待ってから再読み込みしてください
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      {/* flex-wrap：狭い画面では、ボタンを見出しの下に回す */}
      <CardHeader className="flex-wrap items-start">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <FileText className="size-4 text-primary" />
            <CardTitle>{DOC_KINDS[doc.kind].label}</CardTitle>
            <span className="font-mono text-[10px] text-muted-foreground">{doc.id}</span>
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] text-muted-foreground">
            {doc.jobId && <Badge>求人 {doc.jobId}</Badge>}
            {doc.targetRole && <Badge tone="primary">詳しく：{doc.targetRole}</Badge>}
            {doc.company && <Badge tone="success">企業研究：{doc.company.company || doc.company.pageTitle || "あり"}</Badge>}
            <span className="inline-flex items-center gap-1">
              <ShieldCheck className="size-3 text-success" />
              {doc.rounds}往復で仕上げ
              {doc.droppedSentences > 0 && `・根拠が無い／言い過ぎの ${doc.droppedSentences}文を外しました`}
            </span>
          </div>
        </div>
        <div className="flex shrink-0 flex-wrap gap-1">
          <Button size="sm" variant="ghost" onClick={() => setShowFacts((v) => !v)} aria-pressed={showFacts}>
            {showFacts ? <EyeOff /> : <Eye />}
            根拠を{showFacts ? "隠す" : "表示"}
          </Button>
          <CopyButton text={documentToText(doc)} label="全文コピー" />
          {/* ダウンロード：/api/... は next.config.ts の rewrites でバックエンドへ。ファイル名はバックエンドが付ける */}
          {(["docx", "pdf"] as const).map((f) => (
            <Button key={f} size="sm" variant="secondary" asChild>
              <a href={`/api/documents/${encodeURIComponent(doc.id)}/export?format=${f}`} download>
                <Download />
                {f === "docx" ? "Word" : "PDF"}
              </a>
            </Button>
          ))}
        </div>
      </CardHeader>
      <CardContent className="space-y-5">
        {doc.sections.map((sec, i) => (
          <section key={i} className="space-y-1.5">
            <div className="flex items-center justify-between gap-2 border-b border-border pb-1">
              <h3 className="text-sm font-semibold">{sec.heading}</h3>
              <CopyButton text={sectionToText(sec)} label="コピー" small />
            </div>
            <div className="space-y-1">
              {sec.sentences.map((s, j) => (
                <div key={j} className="text-[13px] leading-relaxed">
                  {sec.project && <span className="mr-1 text-muted-foreground">・</span>}
                  {s.text}
                  {showFacts && (
                    <span className="ml-1 inline-flex flex-wrap gap-1 align-middle">
                      {s.aspiration && s.facts.length === 0 && <Badge>意欲の文（根拠不要）</Badge>}
                      {s.facts.map((f) => (
                        <Badge key={f.ref} tone={KIND_TONE[f.kind]} title={f.label}>
                          {f.ref}
                        </Badge>
                      ))}
                      {s.level && s.level !== "事実" && <Badge tone="warning">{s.level}</Badge>}
                    </span>
                  )}
                </div>
              ))}
            </div>
          </section>
        ))}
      </CardContent>
    </Card>
  );
}

function CopyButton({ text, label, small = false }: { text: string; label: string; small?: boolean }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // クリップボードが使えない環境（http の別ホストなど）では何もしない
    }
  };
  return (
    <Button size="sm" variant={small ? "ghost" : "secondary"} onClick={copy}>
      {copied ? <Check /> : <Copy />}
      {copied ? "コピーしました" : label}
    </Button>
  );
}
