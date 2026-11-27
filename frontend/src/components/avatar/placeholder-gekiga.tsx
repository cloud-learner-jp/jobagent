/**
 * 劇画テーマの仮アバター：オリジナルのハードボイルドな調査員
 * ------------------------------------------------------------
 * 白黒＋赤の差し色、太い墨線、スクリーントーン（網点）、陰のハッチング（斜線）。
 * 既存の作品のキャラクターには似せない（CLAUDE.md の規約）。図形だけで描いたオリジナル。
 * 色は劇画テーマの変数を使う：墨＝--background、紙＝--foreground、差し色＝--primary
 * 画像（public/avatars/gekiga/...）を置くと、その表情は画像に差し替わる。
 */
import { useId } from "react";
import type { Expression } from "@/lib/avatar";

const INK = "var(--background)";
const PAPER = "var(--foreground)";
const RED = "var(--primary)";

export function GekigaFace({ expression }: { expression: Expression }) {
  // 【TypeScript基本②の応用：useId】同じ画面に複数描いても、模様（pattern）の id がぶつからないようにする
  const uid = useId().replace(/:/g, "");
  const tone = `tone-${uid}`;
  const hatch = `hatch-${uid}`;
  const faceClip = `face-${uid}`;

  return (
    <svg viewBox="0 0 100 100" className="size-full" aria-hidden>
      <defs>
        {/* スクリーントーン（網点） */}
        <pattern id={tone} width="4" height="4" patternUnits="userSpaceOnUse">
          <circle cx="2" cy="2" r="0.9" fill={INK} opacity="0.55" />
        </pattern>
        {/* 陰の斜線 */}
        <pattern id={hatch} width="3" height="3" patternUnits="userSpaceOnUse" patternTransform="rotate(35)">
          <line x1="0" y1="0" x2="0" y2="3" stroke={INK} strokeWidth="1.1" />
        </pattern>
        <clipPath id={faceClip}>
          <path d={FACE} />
        </clipPath>
      </defs>

      {/* 背景：紙＋網点。鋭い目のときは赤く染める */}
      <rect width="100" height="100" fill={PAPER} />
      <rect width="100" height="100" fill={`url(#${tone})`} />
      {expression === "sharp" && <rect width="100" height="100" fill={RED} opacity="0.35" />}

      {/* コートと襟、赤いネクタイ */}
      <path d="M4 100 L18 80 Q50 70 82 80 L96 100 Z" fill={INK} />
      <path d="M38 79 L50 93 L62 79 L56 77 L50 84 L44 77 Z" fill={PAPER} stroke={INK} strokeWidth="1.5" />
      <path d="M47.5 85 L52.5 85 L51.5 88 L53 100 L47 100 L48.5 88 Z" fill={RED} stroke={INK} strokeWidth="1.2" />

      {/* 首 */}
      <path d="M42 66 L42 79 L58 79 L58 66 Z" fill={PAPER} stroke={INK} strokeWidth="2.5" />
      <rect x="50" y="66" width="8" height="13" fill={`url(#${hatch})`} />

      {/* 顔：角ばった輪郭。右半分に陰の斜線 */}
      <path d={FACE} fill={PAPER} />
      <g clipPath={`url(#${faceClip})`}>
        <path d="M58 20 L80 20 L80 80 L52 80 Q62 60 58 20 Z" fill={`url(#${hatch})`} />
        {/* 無精ひげ */}
        <g fill={INK} opacity="0.7">
          {STUBBLE.map(([x, y], i) => (
            <circle key={i} cx={x} cy={y} r="0.55" />
          ))}
        </g>
      </g>
      <path d={FACE} fill="none" stroke={INK} strokeWidth="3" strokeLinejoin="round" />

      {/* 髪：後ろへなでつけた、とがった毛先 */}
      <path
        d="M27 38 L28 24 L34 15 L44 10 L56 9 L66 13 L72 21 L73 37 L69 28 L63 22 L57 25 L51 20 L45 24 L38 21 L33 29 Z"
        fill={INK}
      />
      {/* 髪のつや（紙色の細い線） */}
      <path d="M40 15 L52 12 M56 13 L64 16" stroke={PAPER} strokeWidth="1" strokeLinecap="round" />

      {/* ほお骨の線 */}
      <path d="M35 55 L38 61" stroke={INK} strokeWidth="1.8" strokeLinecap="round" />
      <path d="M65 55 L62 61" stroke={INK} strokeWidth="1.8" strokeLinecap="round" />

      {/* 鼻 */}
      <path d="M51 45 L48 56 L53 57" fill="none" stroke={INK} strokeWidth="2" strokeLinejoin="round" />

      <Brows expression={expression} />
      <Eyes expression={expression} />
      <Mouth expression={expression} />
    </svg>
  );
}

// 角ばった輪郭（あご・ほお）
const FACE = "M30 34 L32 24 Q50 13 68 24 L70 34 L69 51 L63 65 L50 72 L37 65 L31 51 Z";

// 無精ひげの点（あごの周り）。固定の配列なので、描くたびに位置が変わらない
const STUBBLE: [number, number][] = [
  [40, 64], [43, 66], [46, 68], [50, 69], [54, 68], [57, 66], [60, 64],
  [42, 62], [58, 62], [45, 65.5], [55, 65.5], [48, 70], [52, 70],
];

function Brows({ expression }: { expression: Expression }) {
  const common = { stroke: INK, strokeWidth: 4, strokeLinecap: "round" as const };
  switch (expression) {
    case "sharp": // 眉を強く寄せる
      return (
        <g {...common}>
          <path d="M34 37 L47 44" />
          <path d="M66 37 L53 44" />
        </g>
      );
    case "think": // 片眉を上げる
      return (
        <g {...common}>
          <path d="M35 40 L46 41" />
          <path d="M54 37 L65 35" />
        </g>
      );
    default:
      return (
        <g {...common}>
          <path d="M35 40 L46 42" />
          <path d="M65 40 L54 42" />
        </g>
      );
  }
}

function Eyes({ expression }: { expression: Expression }) {
  switch (expression) {
    case "nod": // 目を伏せる
      return (
        <g stroke={INK} strokeWidth="2.5" strokeLinecap="round">
          <path d="M37 48 L45 49" />
          <path d="M63 48 L55 49" />
        </g>
      );
    case "sharp": // 細く鋭い目＋赤い光
      return (
        <g>
          <path d="M36 47 L46 48 L44 50 L37 49 Z" fill={INK} />
          <path d="M64 47 L54 48 L56 50 L63 49 Z" fill={INK} />
          <circle cx="42" cy="48.5" r="1.2" fill={RED} />
          <circle cx="58" cy="48.5" r="1.2" fill={RED} />
        </g>
      );
    case "think": // 横目
      return (
        <g>
          <path d="M37 47 L45 47" stroke={INK} strokeWidth="2" />
          <path d="M55 46 L63 46" stroke={INK} strokeWidth="2" />
          <circle cx="44" cy="48.5" r="1.7" fill={INK} />
          <circle cx="62" cy="47.5" r="1.7" fill={INK} />
        </g>
      );
    default:
      return (
        <g>
          <path d="M37 47 L45 47" stroke={INK} strokeWidth="2.2" />
          <path d="M63 47 L55 47" stroke={INK} strokeWidth="2.2" />
          <circle cx="41.5" cy="48.6" r="1.8" fill={INK} />
          <circle cx="58.5" cy="48.6" r="1.8" fill={INK} />
        </g>
      );
  }
}

function Mouth({ expression }: { expression: Expression }) {
  switch (expression) {
    case "talk":
      return <path d="M44 61 L56 61 L54.5 65 L45.5 65 Z" fill={INK} />;
    case "sharp":
      return <path d="M43 63 L57 63" stroke={INK} strokeWidth="3" strokeLinecap="round" />;
    case "nod": // 口の端を少し上げる
      return <path d="M44 63 Q51 64.5 57 60.5" fill="none" stroke={INK} strokeWidth="2.2" strokeLinecap="round" />;
    case "think":
      return <path d="M45 63 L55 62" stroke={INK} strokeWidth="2.2" strokeLinecap="round" />;
    default:
      return <path d="M44 63 L56 62.5" stroke={INK} strokeWidth="2.4" strokeLinecap="round" />;
  }
}
