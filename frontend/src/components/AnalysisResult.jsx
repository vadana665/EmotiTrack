import { Link } from "react-router-dom";
import ConfidenceBars from "../charts/ConfidenceBars";
import CrisisResources from "./CrisisResources";
import DemoBanner from "./DemoBanner";
import Disclaimer from "./Disclaimer";
import EmotionBadge from "./EmotionBadge";

/** Renders the structured response of POST /analysis/analyze. */
export default function AnalysisResult({ result }) {
  if (!result) return null;
  const { emotion, safety, demo } = result;
  const isCrisis = safety?.risk_level === "crisis";
  return (
    <div className="analysis">
      {isCrisis && <CrisisResources resources={safety.resources} message={safety.message} />}
      {demo?.emotion && <DemoBanner>{emotion.notice}</DemoBanner>}

      <section className="panel analysis-emotion">
        <div className="analysis-head">
          <div>
            <p className="kicker">Predicted emotion</p>
            <EmotionBadge emotion={emotion.primary} confidence={emotion.confidence} size="lg" />
          </div>
          <p className="muted small">
            Top GoEmotions label: <strong>{emotion.source_label}</strong>
            <br />
            Model: {emotion.model_name}
          </p>
        </div>
        <ConfidenceBars emotions={emotion.all_emotions} />
      </section>

      <div className="split">
        <section className="panel">
          <h3>Recurring themes in this entry</h3>
          {result.themes.length ? (
            <ul className="theme-list">
              {result.theme_details.map((t) => (
                <li key={t.trigger}>
                  <span className="theme-name">{t.trigger}</span>
                  <span className="muted small">seen in {t.frequency} entries</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">This entry doesn't belong to a recurring theme yet.</p>
          )}
          {demo?.themes && <DemoBanner compact>Themes grouped by shared words (TF-IDF), not semantic embeddings.</DemoBanner>}
          <p className="muted small">Themes are recurring text patterns / potential triggers, not clinically validated causes.</p>
        </section>
        <section className="panel">
          <h3>Recent change</h3>
          <p>{result.trend.recent_change}</p>
          {result.trend.dominant_emotion_30d && (
            <p className="muted small">
              Most frequent over 30 days: <EmotionBadge emotion={result.trend.dominant_emotion_30d} size="sm" />
            </p>
          )}
        </section>
      </div>

      <section className="panel summary-panel">
        <div className="summary-head">
          <h3>Reflection</h3>
          <span className="source-tag">
            {result.summary_source === "llm" ? "AI-generated" : result.summary_source === "safety" ? "Safety message" : "Template summary"}
          </span>
        </div>
        <p className="summary-text">{result.summary}</p>
        {demo?.summary && <DemoBanner compact>No language model configured; this summary was produced from a template.</DemoBanner>}
        <h4>Suggestions</h4>
        <ul className="recs">
          {result.recommendations.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
        {result.sources?.length > 0 && (
          <p className="muted small">
            Based on: {result.sources.map((s) => s.title).join(", ")}
          </p>
        )}
      </section>

      {result.journal_entry_id && (
        <p className="small">
          <Link to={`/journal/${result.journal_entry_id}`}>Open this entry</Link>
        </p>
      )}
      <Disclaimer text={result.disclaimer} />
    </div>
  );
}
