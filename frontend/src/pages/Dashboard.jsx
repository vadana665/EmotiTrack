import { Link } from "react-router-dom";
import DistributionChart from "../charts/DistributionChart";
import PlutchikWheel from "../charts/PlutchikWheel";
import TimelineChart from "../charts/TimelineChart";
import DemoBanner from "../components/DemoBanner";
import Disclaimer from "../components/Disclaimer";
import EmotionBadge from "../components/EmotionBadge";
import { EmptyState, ErrorNotice, Loading } from "../components/Feedback";
import { useAuth } from "../context/AuthContext";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";
import { formatDate, pct } from "../utils";

export default function Dashboard() {
  const { user } = useAuth();
  const { data, error, loading, reload } = useAsync(async () => {
    const [trends, themes, recent] = await Promise.all([api.trends(30), api.storedTriggers(), api.listEntries(3)]);
    return { trends, themes, recent };
  });

  if (loading) return <Loading label="Gathering your patterns" />;
  if (error) return <ErrorNotice message={error} onRetry={reload} />;
  const { trends, themes, recent } = data;
  const avgConf = trends.average_confidence?.[trends.dominant_emotion];

  return (
    <div className="dashboard">
      <header className="greeting">
        <p className="kicker">Last 30 days</p>
        <h1>Hello, {user.username}</h1>
        <p className="lede">{trends.change.summary}</p>
      </header>

      {trends.contains_demo_results && (
        <DemoBanner>Some results below come from the demo heuristic, not the fine-tuned BERT model.</DemoBanner>
      )}

      {trends.total_entries === 0 ? (
        <EmptyState title="Nothing to chart yet">
          <p>Write your first entry and EmotiTrack will start mapping emotions over time.</p>
          <Link className="btn-primary" to="/journal/new">Write an entry</Link>
        </EmptyState>
      ) : (
        <>
          <section className="overview">
            <div className="panel wheel-panel">
              <h2>Emotion distribution</h2>
              <PlutchikWheel distribution={trends.distribution} highlight={trends.dominant_emotion} />
            </div>
            <dl className="ledger">
              <div>
                <dt>Entries analysed</dt>
                <dd className="big">{trends.total_entries}</dd>
              </div>
              <div>
                <dt>Most common emotion</dt>
                <dd><EmotionBadge emotion={trends.dominant_emotion} size="lg" /></dd>
              </div>
              <div>
                <dt>Most recent</dt>
                <dd><EmotionBadge emotion={trends.recent_emotion} confidence={trends.recent_confidence} /></dd>
              </div>
              <div>
                <dt>Avg. confidence (dominant)</dt>
                <dd>{avgConf != null ? pct(avgConf) : "n/a"}</dd>
              </div>
              <div>
                <dt>Recurring themes</dt>
                <dd>
                  {themes.length ? (
                    <span className="chips">{themes.slice(0, 4).map((t) => <span className="chip" key={t.trigger}>{t.trigger}</span>)}</span>
                  ) : (
                    <Link to="/triggers">Detect themes</Link>
                  )}
                </dd>
              </div>
            </dl>
          </section>

          <section className="panel">
            <div className="panel-head">
              <h2>Emotion timeline</h2>
              <Link to="/trends" className="btn-link">Full trends</Link>
            </div>
            <TimelineChart timeline={trends.timeline} />
            <p className="muted small">Each dot is one entry; height shows model confidence.</p>
          </section>

          <div className="split">
            <section className="panel">
              <h2>Frequency</h2>
              <DistributionChart frequency={trends.frequency} height={220} />
              {trends.neutral_entries > 0 && (
                <p className="muted small">{trends.neutral_entries} entries were classified as Neutral (not charted).</p>
              )}
            </section>
            <section className="panel">
              <div className="panel-head">
                <h2>Recent entries</h2>
                <Link to="/journal" className="btn-link">All entries</Link>
              </div>
              <ul className="recent-list">
                {recent.items.map((e) => (
                  <li key={e.id}>
                    <Link to={`/journal/${e.id}`}>
                      <span className="recent-date">{formatDate(e.created_at)}</span>
                      <span className="recent-title">{e.title || e.content.slice(0, 60)}</span>
                    </Link>
                    <EmotionBadge emotion={e.analysis?.primary_emotion} size="sm" />
                  </li>
                ))}
              </ul>
            </section>
          </div>
        </>
      )}
      <Disclaimer />
    </div>
  );
}
