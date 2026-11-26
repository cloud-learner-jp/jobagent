// マッチ度を円グラフで表示する小さな部品（SVGで描画）
type ScoreRingProps = {
  score: number; // 0〜100
  size?: number; // 省略時は 52
};

export function ScoreRing({ score, size = 52 }: ScoreRingProps) {
  const stroke = 4;
  const r = (size - stroke) / 2;
  const circumference = 2 * Math.PI * r;
  const offset = circumference * (1 - score / 100);

  // 点数で色を変える
  const color = score >= 85 ? "var(--success)" : score >= 75 ? "var(--primary)" : "var(--warning)";

  return (
    <div className="relative shrink-0" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="rgb(255 255 255 / 0.08)" strokeWidth={stroke} />
        <circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          stroke={color}
          strokeWidth={stroke}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          style={{ filter: `drop-shadow(0 0 6px ${color})` }}
        />
      </svg>
      <span className="absolute inset-0 grid place-items-center font-mono text-sm font-semibold">{score}</span>
    </div>
  );
}
