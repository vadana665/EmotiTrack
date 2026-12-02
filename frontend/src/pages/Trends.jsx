import { useState } from "react";
import DistributionChart from "../charts/DistributionChart";
import PlutchikWheel from "../charts/PlutchikWheel";
import TimelineChart from "../charts/TimelineChart";
import WeeklyChart from "../charts/WeeklyChart";
import DemoBanner from "../components/DemoBanner";
import Disclaimer from "../components/Disclaimer";
import EmotionBadge from "../components/EmotionBadge";
import { EmptyState, ErrorNotice, Loading } from "../components/Feedback";
import PageHeader from "../components/PageHeader";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";
import { pct } from "../utils";

const RANGES = [7, 30, 90, 365];

export default function Trends() {
  const [days, setDays] = useState(30);
  const { data: t, error, loading, reload } = useAsync(() => api.trends(days), [days]);

  return (
    <div>
      <PageHeader title="Trends" lede="How your predicted emotions shift over time."
        actions={
          <div className="segmented" role="group" aria-label="Time range">
            {RANGES.map((d) => (
              <button key={d} className={d === days ? "on" : ""} onClick={() => setDays(d)}>
                {d === 365 ? "1 year" : `${d} days`}
              </button>
            ))}
          </div>
        } />
      <ErrorNotice message={error} onRetry={reload} />
      {loading && <Loading />}
      {t && t.total_entries === 0 && <EmptyState title="No analysed entries in this range" />}
      {t && t.total_entries > 0 && (
        <>
          {t.contains_demo_results && <DemoBanner>Trends include demo-heuristic results, not BERT predictions.</DemoBanner>}
          <section className="panel change-panel">
            <h2>What changed</h2>
            <p className="lede">{t.change.summary}</p>
            {t.change.notable_changes.length > 0 && (
              <ul className="change-list">
                {t.change.notable_changes.map((c) => (
                  <li key={c.emotion}>
                    <EmotionBadge emotion={c.emotion} size="sm" />
                    <span>{pct(c.previous_share)} to {pct(c.current_share)}</span>
                    <span className={c.delta > 0 ? "up" : "down"}>{c.delta > 0 ? "+" : ""}{pct(c.delta)}</span>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <div className="split">
            <section className="panel">
              <h2>Distribution</h2>
              <PlutchikWheel distribution={t.distribution} highlight={t.dominant_emotion} size={240} />
            </section>
            <section className="panel">
              <h2>Summary</h2>
              <dl className="facts">
                <dt>Entries</dt><dd>{t.total_entries}</dd>
                <dt>Dominant</dt><dd><EmotionBadge emotion={t.dominant_emotion} size="sm" /></dd>
                <dt>Most recent</dt><dd><EmotionBadge emotion={t.recent_emotion} size="sm" /></dd>
                <dt>Longest run</dt>
                <dd>{t.longest_streak ? `${t.longest_streak.emotion}, ${t.longest_streak.length} entries in a row` : "n/a"}</dd>
                <dt>Recurring</dt>
                <dd>{t.recurring_emotions.length ? t.recurring_emotions.map((r) => r.emotion).join(", ") : "None yet"}</dd>
              </dl>
              <h3>Average confidence</h3>
              <ul className="avg-conf">
                {Object.entries(t.average_confidence).map(([emotion, value]) => (
                  <li key={emotion}><EmotionBadge emotion={emotion} size="sm" /> {pct(value)}</li>
                ))}
              </ul>
            </section>
          </div>
          <section className="panel">
            <h2>Timeline</h2>
            <TimelineChart timeline={t.timeline} />
          </section>
          <div className="split">
            <section className="panel">
              <h2>Weekly</h2>
              <WeeklyChart weekly={t.weekly} />
            </section>
            <section className="panel">
              <h2>Frequency</h2>
              <DistributionChart frequency={t.frequency} height={260} />
            </section>
          </div>
          <section className="panel">
            <h2>Daily</h2>
            <table className="table">
              <thead><tr><th>Date</th><th>Entries</th><th>Dominant</th><th>Avg. confidence</th></tr></thead>
              <tbody>
                {[...t.daily].reverse().map((d) => (
                  <tr key={d.date}>
                    <td>{d.date}</td><td>{d.total}</td>
                    <td><EmotionBadge emotion={d.dominant || "Neutral"} size="sm" /></td>
                    <td>{d.average_confidence != null ? pct(d.average_confidence) : ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </section>
        </>
      )}
      <Disclaimer />
    </div>
  );
}
