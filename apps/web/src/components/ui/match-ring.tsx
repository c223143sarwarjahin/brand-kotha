/** The circular match-score ring from the prototype's pitch-review and
 * campaign-detail screens — a conic gradient via a plain CSS background,
 * no chart library needed for a single ring. */
export function MatchRing({ score, size = 72 }: { score: number; size?: number }) {
  const color = score >= 75 ? "#059669" : score >= 50 ? "#d97706" : "#64748b";
  return (
    <div
      className="relative flex shrink-0 items-center justify-center rounded-full"
      style={{
        width: size,
        height: size,
        background: `conic-gradient(${color} ${score * 3.6}deg, #e2e8f0 0deg)`,
      }}
    >
      <div
        className="flex items-center justify-center rounded-full bg-white font-display font-extrabold text-ink-900"
        style={{ width: size - 10, height: size - 10, fontSize: size / 4.5 }}
      >
        {score}%
      </div>
    </div>
  );
}
