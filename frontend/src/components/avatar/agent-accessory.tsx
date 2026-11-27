/**
 * エージェントごとの小物（仮アバターの上に重ねる）
 * ------------------------------------------------------------
 *   writer       … ④書類作成（元新聞記者）：耳にかけた鉛筆と丸メガネ
 *   fact_checker … ⑤事実確認（調査員）：つば付きの帽子
 *   recruiter    … ⑤'採用担当役（人事のプロ）：四角い太縁のメガネ
 *   parser       … ②解析担当（企業研究）：虫めがね
 * 図形だけで描いたオリジナル（既存の作品のキャラクターには似せない）。
 * 本番の絵（public/avatars/...）を置いたときは、絵の側に小物を描くので、ここは仮の目印。
 */
import type { AvatarAgent } from "@/lib/avatar";
import type { Theme } from "@/lib/theme";

export function AgentAccessory({ agent, theme }: { agent: AvatarAgent; theme: Theme }) {
  // 劇画テーマは「墨＝--background、紙＝--foreground」、シンプルテーマはその逆
  const ink = theme === "gekiga" ? "var(--background)" : "var(--foreground)";
  const paper = theme === "gekiga" ? "var(--foreground)" : "var(--card)";
  const accent = "var(--primary)";

  switch (agent) {
    case "writer":
      return (
        <svg viewBox="0 0 100 100" className="absolute inset-0 size-full" aria-hidden>
          <g transform="rotate(35 80 22)">
            <rect x="74" y="8" width="7" height="30" fill={accent} stroke={ink} strokeWidth="1.8" />
            <path d="M74 38 L77.5 46 L81 38 Z" fill={paper} stroke={ink} strokeWidth="1.5" />
          </g>
          <g fill="none" stroke={ink} strokeWidth="2.4">
            <circle cx="37" cy="48" r="8.5" />
            <circle cx="63" cy="48" r="8.5" />
            <path d="M45.5 48 Q50 45 54.5 48" />
          </g>
        </svg>
      );
    case "fact_checker":
      return (
        <svg viewBox="0 0 100 100" className="absolute inset-0 size-full" aria-hidden>
          <path d="M30 22 Q32 4 50 4 Q68 4 70 22 Z" fill={ink} />
          <rect x="30" y="17" width="40" height="5" fill={accent} />
          <ellipse cx="50" cy="23" rx="34" ry="5" fill={ink} />
        </svg>
      );
    case "recruiter":
      return (
        <svg viewBox="0 0 100 100" className="absolute inset-0 size-full" aria-hidden>
          <g fill="none" stroke={ink} strokeWidth="3.4">
            <rect x="27" y="42" width="19" height="12" rx="2" />
            <rect x="54" y="42" width="19" height="12" rx="2" />
            <path d="M46 46 L54 46" />
          </g>
          <path d="M27 43 L46 43" stroke={accent} strokeWidth="1.6" />
        </svg>
      );
    case "parser":
      return (
        <svg viewBox="0 0 100 100" className="absolute inset-0 size-full" aria-hidden>
          <circle cx="76" cy="76" r="11" fill={paper} fillOpacity="0.5" stroke={ink} strokeWidth="3" />
          <path d="M84 84 L95 95" stroke={accent} strokeWidth="5" strokeLinecap="round" />
        </svg>
      );
    default:
      return null;
  }
}
