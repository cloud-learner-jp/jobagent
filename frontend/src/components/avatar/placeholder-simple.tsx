/**
 * シンプルテーマの仮アバター（かわいい丸顔）。オリジナルの図形だけで描いている。
 * 画像（public/avatars/simple/...）を置くと、その表情は画像に差し替わる。
 */
import type { Expression } from "@/lib/avatar";

export function SimpleFace({ expression }: { expression: Expression }) {
  return (
    <svg viewBox="0 0 100 100" className="size-full" aria-hidden>
      {/* 顔 */}
      <circle cx="50" cy="52" r="40" fill="var(--card)" stroke="var(--border-strong)" strokeWidth="2" />
      {/* ほっぺ */}
      <ellipse cx="27" cy="62" rx="7" ry="4.5" fill="var(--primary)" opacity="0.28" />
      <ellipse cx="73" cy="62" rx="7" ry="4.5" fill="var(--primary)" opacity="0.28" />
      <Eyes expression={expression} />
      <Mouth expression={expression} />
      {expression === "think" && (
        <g fill="var(--muted-foreground)">
          <circle cx="80" cy="20" r="3" />
          <circle cx="88" cy="12" r="2" />
        </g>
      )}
    </svg>
  );
}

function Eyes({ expression }: { expression: Expression }) {
  const ink = "var(--foreground)";
  switch (expression) {
    case "nod": // にっこり閉じた目
      return (
        <g stroke={ink} strokeWidth="3.5" fill="none" strokeLinecap="round">
          <path d="M30 47 Q36 41 42 47" />
          <path d="M58 47 Q64 41 70 47" />
        </g>
      );
    case "sharp": // きりっとした目
      return (
        <g>
          <g stroke={ink} strokeWidth="3.5" strokeLinecap="round">
            <path d="M28 38 L42 43" />
            <path d="M72 38 L58 43" />
          </g>
          <ellipse cx="36" cy="50" rx="4" ry="3" fill={ink} />
          <ellipse cx="64" cy="50" rx="4" ry="3" fill={ink} />
        </g>
      );
    case "think": // 上を見る
      return (
        <g fill={ink}>
          <circle cx="38" cy="44" r="4.5" />
          <circle cx="66" cy="44" r="4.5" />
        </g>
      );
    default:
      return (
        <g fill={ink}>
          <circle cx="36" cy="48" r="5" />
          <circle cx="64" cy="48" r="5" />
          <circle cx="37.5" cy="46.5" r="1.6" fill="var(--card)" />
          <circle cx="65.5" cy="46.5" r="1.6" fill="var(--card)" />
        </g>
      );
  }
}

function Mouth({ expression }: { expression: Expression }) {
  const stroke = "var(--accent-cyan)";
  switch (expression) {
    case "talk":
      return <ellipse cx="50" cy="68" rx="6" ry="5" fill={stroke} opacity="0.9" />;
    case "think":
      return <path d="M44 69 L56 67" stroke={stroke} strokeWidth="3" strokeLinecap="round" />;
    case "sharp":
      return <path d="M42 69 L58 69" stroke={stroke} strokeWidth="3" strokeLinecap="round" />;
    default:
      return <path d="M40 65 Q50 74 60 65" stroke={stroke} strokeWidth="3" fill="none" strokeLinecap="round" />;
  }
}
