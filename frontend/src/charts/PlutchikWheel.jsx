import { colorFor, PLUTCHIK } from "../constants/emotions";
import { pct } from "../utils";

/**
 * Plutchik-style wheel: eight petals in canonical order. Each petal's length grows with the
 * share of entries predicted as that emotion, so the shape of the wheel is the distribution.
 */
export default function PlutchikWheel({ distribution = {}, size = 260, highlight }) {
  const c = size / 2;
  const inner = size * 0.12;
  const maxR = size * 0.46;
  const minR = size * 0.2;
  const max = Math.max(0.0001, ...PLUTCHIK.map((e) => distribution[e] || 0));
  const step = (2 * Math.PI) / PLUTCHIK.length;

  const petal = (i, share) => {
    const r = minR + (maxR - minR) * (share / max);
    const a0 = -Math.PI / 2 + i * step - step / 2 + 0.05;
    const a1 = a0 + step - 0.1;
    const mid = (a0 + a1) / 2;
    const p = (a, rad) => [c + rad * Math.cos(a), c + rad * Math.sin(a)];
    const [x0, y0] = p(a0, inner);
    const [x1, y1] = p(a0, r * 0.82);
    const [tx, ty] = p(mid, r * 1.06);
    const [x2, y2] = p(a1, r * 0.82);
    const [x3, y3] = p(a1, inner);
    return `M${x0},${y0} L${x1},${y1} Q${tx},${ty} ${x2},${y2} L${x3},${y3} A${inner},${inner} 0 0 0 ${x0},${y0} Z`;
  };

  return (
    <figure className="wheel">
      <svg viewBox={`0 0 ${size} ${size}`} width="100%" role="img"
        aria-label={`Emotion wheel: ${PLUTCHIK.map((e) => `${e} ${pct(distribution[e])}`).join(", ")}`}>
        <circle cx={c} cy={c} r={maxR} fill="none" stroke="var(--line)" strokeDasharray="2 5" />
        <circle cx={c} cy={c} r={minR} fill="none" stroke="var(--line)" />
        {PLUTCHIK.map((emotion, i) => {
          const share = distribution[emotion] || 0;
          const dim = highlight && highlight !== emotion;
          return (
            <path key={emotion} d={petal(i, share)} fill={colorFor(emotion)}
              opacity={share > 0 ? (dim ? 0.35 : 0.92) : 0.18} stroke="var(--surface)" strokeWidth="1.5">
              <title>{`${emotion}: ${pct(share)}`}</title>
            </path>
          );
        })}
        {PLUTCHIK.map((emotion, i) => {
          const a = -Math.PI / 2 + i * step;
          const x = c + maxR * 0.62 * Math.cos(a);
          const y = c + maxR * 0.62 * Math.sin(a);
          return (distribution[emotion] || 0) >= 0.12 ? (
            <text key={emotion} x={x} y={y} textAnchor="middle" dominantBaseline="middle" className="wheel-label">
              {pct(distribution[emotion])}
            </text>
          ) : null;
        })}
      </svg>
      <figcaption className="wheel-legend">
        {PLUTCHIK.map((e) => (
          <span key={e}>
            <i style={{ background: colorFor(e) }} />
            {e}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}
