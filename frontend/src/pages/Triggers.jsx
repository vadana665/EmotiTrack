import { useState } from "react";
import DemoBanner from "../components/DemoBanner";
import EmotionBadge from "../components/EmotionBadge";
import { EmptyState, ErrorNotice, Loading } from "../components/Feedback";
import PageHeader from "../components/PageHeader";
import { useAsync } from "../hooks/useAsync";
import { api, errorMessage } from "../services/api";
import { pct } from "../utils";

export default function Triggers() {
  const stored = useAsync(() => api.storedTriggers());
  const [run, setRun] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const detect = async () => {
    setBusy(true);
    setError("");
    try {
      setRun(await api.detectTriggers());
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const clusters = run ? run.clusters : stored.data || [];
  const max = Math.max(1, ...clusters.map((c) => c.frequency));

  return (
    <div>
      <PageHeader title="Recurring themes"
        lede="Entries that talk about similar things are grouped together. These are recurring text themes / potential triggers, not clinically validated causes."
        actions={<button className="btn-primary" onClick={detect} disabled={busy}>{busy ? "Grouping entries" : "Refresh themes"}</button>} />
      <ErrorNotice message={error || stored.error} />
      {(stored.loading || busy) && <Loading />}
      {run && (
        <p className="muted small">
          {run.entries_analyzed} entries analysed with {run.embedder}, similarity threshold {pct(run.similarity_threshold)}.
        </p>
      )}
      {run && !run.is_semantic && <DemoBanner>{run.notice}</DemoBanner>}
      {!stored.loading && !busy && clusters.length === 0 && (
        <EmptyState title="No recurring themes yet">
          <p>Themes appear once at least two entries discuss something similar. Try refreshing after a few entries.</p>
        </EmptyState>
      )}
      <div className="themes">
        {clusters.map((c) => (
          <article key={c.trigger} className="theme">
            <header>
              <h3>{c.trigger}</h3>
              <span className="theme-count">{c.frequency} entries</span>
            </header>
            <div className="theme-meter"><span style={{ width: `${(c.frequency / max) * 100}%` }} /></div>
            <p className="chips">{c.keywords.map((k) => <span className="chip" key={k}>{k}</span>)}</p>
            <p className="theme-emotions">
              {c.associated_emotions.map((e) => <EmotionBadge key={e} emotion={e} size="sm" />)}
            </p>
            <p className="muted small">Similarity within group: {pct(c.cohesion)}</p>
          </article>
        ))}
      </div>
    </div>
  );
}
