import { colorFor } from "../constants/emotions";
import { pct } from "../utils";

export default function EmotionBadge({ emotion, confidence, size = "md" }) {
  if (!emotion) return <span className="badge badge-empty">No analysis</span>;
  const color = colorFor(emotion);
  return (
    <span className={`badge badge-${size}`} style={{ "--emo": color }}>
      <span className="badge-dot" aria-hidden="true" />
      {emotion}
      {confidence != null && <span className="badge-conf">{pct(confidence)}</span>}
    </span>
  );
}
