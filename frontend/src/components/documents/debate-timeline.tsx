"use client";

/**
 * 掛け合いのタイムライン（④書く → ⑤裏を取る → ⑤'人事 を往復ごとに表示）
 * ------------------------------------------------------------
 * - 書く役：原稿の文の数。原稿は折りたたみで中身も見られる（差し戻された文は取り消し線）
 * - 事実確認：差し戻した文と理由。差し戻しがあれば、トゲのフキダシと鋭い目
 * - 採用担当役：人事の一言と指摘
 * テーマが「劇画」ならフキダシは漫画風、「シンプル」なら普通の吹き出し。
 */
import { AnimatePresence, motion } from "motion/react";
import { AlertTriangle, ExternalLink, Loader2 } from "lucide-react";
import type { AvatarAgent, AvatarMood } from "@/lib/avatar";
import { AGENT_NAME } from "@/lib/avatar";
import type {
  CompanyInfo, DebateAgent, DraftSectionView, ReviewComment, SentenceCheck,
} from "@/lib/types";
import { AgentAvatar } from "@/components/avatar/agent-avatar";
import { MangaBubble } from "@/components/gekiga/manga-bubble";
import { useTheme } from "@/components/theme/theme-provider";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export type RoundView = {
  round: number;
  draft?: DraftSectionView[];
  check?: { rejected: number; checks: SentenceCheck[] };
  review?: { satisfied: boolean; verdictLine: string; comments: ReviewComment[] };
};

export type Current = { agent: DebateAgent; round: number; message: string } | null;

type Props = {
  rounds: RoundView[];
  current: Current;
  company: CompanyInfo | null;
  notices: string[];
  rejectedLine: (round: number) => string; // 差し戻しのセリフ（劇画テーマ用）
};

export function DebateTimeline({ rounds, current, company, notices, rejectedLine }: Props) {
  const researching = current?.agent === "parser";

  return (
    <div className="space-y-4">
      {/* 企業研究 */}
      {(researching || company) && (
        <Speech agent="parser" mood={researching ? "thinking" : "nodding"}>
          {company ? <CompanyCard company={company} /> : <Thinking message={current!.message} />}
        </Speech>
      )}
      {notices.map((n, i) => (
        <p key={i} className="flex items-start gap-2 rounded-lg border border-warning/30 bg-warning/10 px-3 py-2 text-xs text-warning">
          <AlertTriangle className="mt-0.5 size-3.5 shrink-0" />
          {n}
        </p>
      ))}

      <AnimatePresence initial={false}>
        {rounds.map((r) => (
          <motion.section
            key={r.round}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            className="space-y-3 rounded-2xl border border-border bg-card/40 p-3 sm:p-4"
          >
            <h3 className="text-[11px] font-semibold tracking-wide text-muted-foreground">{r.round}往復目</h3>
            <WriterRow round={r} current={current} />
            {(r.check || isActive(current, "fact_checker", r.round)) && (
              <CheckerRow round={r} current={current} line={rejectedLine(r.round)} />
            )}
            {(r.review || isActive(current, "recruiter", r.round)) && <RecruiterRow round={r} current={current} />}
          </motion.section>
        ))}
      </AnimatePresence>

      {/* まだ1往復目の原稿が届いていない（書く役が考え中） */}
      {current?.agent === "writer" && !rounds.some((r) => r.round === current.round) && (
        <Speech agent="writer" mood="thinking">
          <Thinking message={current.message} />
        </Speech>
      )}
    </div>
  );
}

function isActive(current: Current, agent: DebateAgent, round: number): boolean {
  return current?.agent === agent && current.round === round;
}

// ── 各役の行 ───────────────────────────────────────
function WriterRow({ round, current }: { round: RoundView; current: Current }) {
  if (!round.draft) {
    return isActive(current, "writer", round.round) ? (
      <Speech agent="writer" mood="thinking"><Thinking message={current!.message} /></Speech>
    ) : null;
  }
  const count = round.draft.reduce((n, s) => n + s.sentences.length, 0);
  const verdicts = new Map(round.check?.checks.map((c) => [c.id, c]) ?? []);
  return (
    <Speech agent="writer" mood="nodding" line={round.round === 1 ? "書けた。読んでくれ" : "直した。もう一度頼む"}>
      <details className="group text-xs">
        <summary className="cursor-pointer select-none text-muted-foreground hover:text-foreground">
          原稿を見る（{round.draft.length}見出し・{count}文）
        </summary>
        <div className="mt-2 space-y-2">
          {round.draft.map((sec) => (
            <div key={sec.heading + sec.project}>
              <p className="text-[11px] font-semibold">{sec.heading}</p>
              <ul className="mt-0.5 space-y-0.5">
                {sec.sentences.map((s) => {
                  const v = verdicts.get(s.id);
                  const ng = v && v.verdict !== "OK";
                  return (
                    <li key={s.id} className={cn("leading-relaxed", ng && "text-danger line-through decoration-danger/60")}>
                      <span className="mr-1 font-mono text-[10px] text-muted-foreground no-underline">{s.id}</span>
                      {s.text}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      </details>
    </Speech>
  );
}

function CheckerRow({ round, current, line }: { round: RoundView; current: Current; line: string }) {
  if (!round.check) {
    return <Speech agent="fact_checker" mood="thinking"><Thinking message={current!.message} /></Speech>;
  }
  const { rejected, checks } = round.check;
  const text = new Map(round.draft?.flatMap((s) => s.sentences).map((s) => [s.id, s.text]) ?? []);
  const ng = checks.filter((c) => c.verdict !== "OK");
  return (
    <Speech
      agent="fact_checker"
      mood={rejected > 0 ? "sharp" : "nodding"}
      line={rejected > 0 ? line : "全文、裏が取れた"}
      notice={rejected > 0 ? `${rejected}文を差し戻しました（根拠と合わない・言い過ぎ）` : "すべての文に根拠がありました"}
      spiky={rejected > 0}
    >
      {ng.length > 0 && (
        <ul className="space-y-1.5 text-xs">
          {ng.map((c) => (
            <li key={c.id} className="rounded-lg border border-danger/25 bg-danger/5 px-2.5 py-1.5">
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge tone="danger">{c.verdict}</Badge>
                {c.expressionLevel && <Badge tone="warning">{c.expressionLevel}</Badge>}
                <span className="font-mono text-[10px] text-muted-foreground">{c.id}</span>
              </div>
              <p className="mt-1 text-muted-foreground line-through decoration-danger/50">{text.get(c.id)}</p>
              {c.note && <p className="mt-0.5 font-medium text-danger">{c.note}</p>}
            </li>
          ))}
        </ul>
      )}
    </Speech>
  );
}

function RecruiterRow({ round, current }: { round: RoundView; current: Current }) {
  if (!round.review) {
    return <Speech agent="recruiter" mood="thinking"><Thinking message={current!.message} /></Speech>;
  }
  const { satisfied, verdictLine, comments } = round.review;
  return (
    <Speech
      agent="recruiter"
      mood={satisfied ? "nodding" : "sharp"}
      line={verdictLine}
      notice={satisfied ? "書類選考を通す水準です" : `${comments.length}点の指摘で突き返しました`}
      spiky={!satisfied}
    >
      {comments.length > 0 && (
        <ul className="space-y-1 text-xs">
          {comments.map((c, i) => (
            <li key={i} className="flex gap-2">
              <span className="shrink-0 font-mono text-[10px] text-muted-foreground">{c.target}</span>
              <span>
                {c.comment}
                {c.facts.length > 0 && (
                  <span className="ml-1 font-mono text-[10px] text-primary">（{c.facts.join(", ")}）</span>
                )}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Speech>
  );
}

// ── 共通の部品 ─────────────────────────────────────
/**
 * アバター＋フキダシ＋詳細。
 *   line   … キャラクターのセリフ（劇画テーマで漫画のフキダシに出す）
 *   notice … 何が起きたかを素直に書いた文（シンプルテーマで出す）
 */
function Speech({
  agent, mood, line, notice, spiky = false, children,
}: {
  agent: AvatarAgent;
  mood: AvatarMood;
  line?: string;
  notice?: string;
  spiky?: boolean;
  children?: React.ReactNode;
}) {
  const { theme } = useTheme();
  const gekiga = theme === "gekiga";
  const head = gekiga ? line : notice ?? line;

  return (
    <div className="flex gap-3">
      <div className="flex w-14 shrink-0 flex-col items-center gap-1">
        <AgentAvatar agent={agent} mood={mood} size={44} />
        {/* relative：鋭い目の集中線（アバターからはみ出す）より手前に、名前と本文を出す */}
        <span className="relative text-center text-[10px] leading-tight text-muted-foreground">{AGENT_NAME[agent]}</span>
      </div>
      <div className="relative min-w-0 flex-1 space-y-2 pt-1">
        {head &&
          (gekiga ? (
            <MangaBubble text={head} spiky={spiky} size="sm" className="inline-block" tail={spiky ? "none" : "left"} />
          ) : (
            <p className={cn("text-xs font-medium", spiky ? "text-danger" : "text-foreground")}>{head}</p>
          ))}
        {children}
      </div>
    </div>
  );
}

function Thinking({ message }: { message: string }) {
  return (
    <p className="flex items-center gap-2 text-xs text-muted-foreground">
      <Loader2 className="size-3.5 animate-spin" />
      {message}
    </p>
  );
}

function CompanyCard({ company }: { company: CompanyInfo }) {
  return (
    <div className="space-y-2 rounded-lg border border-border bg-card/60 p-3 text-xs">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">{company.company || company.pageTitle || "応募先企業"}</span>
        {company.url ? (
          // 外部サイトへのリンク：新しいタブで開き、開いた先からこの画面を操作させない（noopener）
          <a href={company.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-0.5 text-[11px] text-primary hover:underline">
            公式サイト <ExternalLink className="size-3" />
          </a>
        ) : (
          <Badge>貼り付けた本文</Badge>
        )}
      </div>
      {company.business && <p className="text-muted-foreground">{company.business}</p>}
      <Chips label="求める人物像" items={company.idealCandidate} tone="primary" />
      <Chips label="価値観" items={company.values} tone="success" />
      {company.idealCandidate.length + company.values.length === 0 && (
        <p className="text-[11px] text-warning">求める人物像・価値観を読み取れませんでした（事業の情報だけを使います）</p>
      )}
    </div>
  );
}

function Chips({ label, items, tone }: { label: string; items: string[]; tone: "primary" | "success" }) {
  if (!items.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-1">
      <span className="mr-1 text-[10px] text-muted-foreground">{label}</span>
      {items.map((x) => (
        <Badge key={x} tone={tone}>{x}</Badge>
      ))}
    </div>
  );
}
