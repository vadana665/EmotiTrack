import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import ConfidenceBars from "../charts/ConfidenceBars";
import AnalysisResult from "../components/AnalysisResult";
import DemoBanner from "../components/DemoBanner";
import Disclaimer from "../components/Disclaimer";
import EmotionBadge from "../components/EmotionBadge";
import { ErrorNotice, Loading } from "../components/Feedback";
import { useAsync } from "../hooks/useAsync";
import { api, errorMessage } from "../services/api";
import { formatDateTime } from "../utils";

export default function JournalAnalysis() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: entry, error, loading, reload } = useAsync(() => api.getEntry(id), [id]);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState("");

  const analyze = async () => {
    setBusy(true);
    setActionError("");
    try {
      setResult(await api.analyze({ journal_entry_id: Number(id) }));
      reload();
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!window.confirm("Delete this entry permanently?")) return;
    try {
      await api.deleteEntry(id);
      navigate("/journal");
    } catch (err) {
      setActionError(errorMessage(err));
    }
  };

  if (loading && !entry) return <Loading />;
  if (error) return <ErrorNotice message={error} />;
  const a = entry.analysis;

  return (
    <div>
      <p className="small"><Link to="/journal">Back to history</Link></p>
      <article className="entry">
        <p className="kicker">{formatDateTime(entry.created_at)}</p>
        <h1>{entry.title || "Untitled entry"}</h1>
        <div className="entry-text">{entry.content}</div>
        <div className="entry-actions">
          <button className="btn-primary" onClick={analyze} disabled={busy}>
            {busy ? "Analysing" : result ? "Analyse again" : "Full analysis"}
          </button>
          <button className="btn-quiet danger" onClick={remove}>Delete</button>
        </div>
      </article>
      <ErrorNotice message={actionError} />
      {!result && a && (
        <section className="panel">
          <h3>Stored emotion analysis</h3>
          {a.is_demo && <DemoBanner compact />}
          <p><EmotionBadge emotion={a.primary_emotion} confidence={a.confidence} size="lg" /></p>
          <p className="muted small">Source label: {a.source_emotion} · model: {a.model_name}</p>
          <ConfidenceBars emotions={a.all_emotions} />
          <Disclaimer />
        </section>
      )}
      {busy && <Loading label="Running the pipeline" />}
      <AnalysisResult result={result} />
    </div>
  );
}
