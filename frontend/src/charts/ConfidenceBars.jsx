import { colorFor } from "../constants/emotions";
import { pct } from "../utils";

/** Per-category scores for a single prediction. */
export default function ConfidenceBars({ emotions = [] }) {
  return (
    <ul className="conf-bars">
      {emotions.map(({ emotion, confidence }) => (
        <li key={emotion}>
          <span className="conf-label">{emotion}</span>
          <span className="conf-track">
            <span className="conf-fill" style={{ width: pct(confidence, 1), background: colorFor(emotion) }} />
          </span>
          <span className="conf-value">{pct(confidence)}</span>
        </li>
      ))}
    </ul>
  );
}
