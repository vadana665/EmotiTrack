import { useState } from "react";
import DemoBanner from "../components/DemoBanner";
import EmotionBadge from "../components/EmotionBadge";
import { EmptyState, ErrorNotice, Loading } from "../components/Feedback";
import PageHeader from "../components/PageHeader";
import SharedInsightView from "../components/SharedInsightView";
import { useAuth } from "../context/AuthContext";
import { useAsync } from "../hooks/useAsync";
import { api, errorMessage } from "../services/api";
import { formatDate, isoDay } from "../utils";

const OPTIONS = [
  { type: "emotion_trends", label: "Emotion trends", hint: "Dominant emotions, distribution and recent change" },
  { type: "recurring_themes", label: "Recurring themes", hint: "Theme labels, frequencies and associated emotions" },
  { type: "weekly_summary", label: "Weekly summary", hint: "Entries and dominant emotion per week" },
  { type: "journal_entry", label: "Selected journal entry", hint: "The full text of entries you pick below" },
];

function TherapistView() {
  const { data, error, loading, reload } = useAsync(() => api.sharedInsights());
  return (
    <div>
      <PageHeader title="Shared with me"
        lede="You can only see insights that users explicitly chose to share with you. Raw journals are never visible unless a user selected a specific entry." />
      <ErrorNotice message={error} onRetry={reload} />
      {loading && <Loading />}
      {data?.length === 0 && <EmptyState title="Nothing has been shared with you yet" />}
      {data?.map((insight) => <SharedInsightView key={insight.id} insight={insight} perspective="therapist" />)}
    </div>
  );
}

function ShareForm({ onShared }) {
  const today = new Date();
  const [period, setPeriod] = useState({ start: isoDay(new Date(today - 29 * 864e5)), end: isoDay(today) });
  const candidates = useAsync(() => api.insightCandidates(period.start, period.end), [period.start, period.end]);
  const [selected, setSelected] = useState([]);
  const [entryIds, setEntryIds] = useState([]);
  const [therapist, setTherapist] = useState("");
  const [note, setNote] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  const toggle = (list, setList, value) =>
    setList(list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);

  const submit = async (e) => {
    e.preventDefault();
    setError("");
    setDone("");
    if (!selected.length) return setError("Select at least one insight to share.");
    if (selected.includes("journal_entry") && !entryIds.length) return setError("Pick the journal entries to include.");
    if (!confirmed) return setError("Please confirm that you want to share the selected information.");
    setBusy(true);
    try {
      const insight = await api.shareInsights({
        therapist_username: therapist.trim(), insight_types: selected,
        period_start: period.start, period_end: period.end,
        journal_entry_ids: selected.includes("journal_entry") ? entryIds : [],
        user_note: note.trim() || null, confirm: true,
      });
      setDone(`Shared "${insight.title}" with ${insight.therapist_username}.`);
      setSelected([]); setEntryIds([]); setNote(""); setConfirmed(false);
      onShared();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const preview = (type) => candidates.data?.candidates.find((c) => c.type === type)?.preview;

  return (
    <form className="panel share-form" onSubmit={submit}>
      <h2>Share insights with a therapist</h2>
      <p className="muted">
        Everything is private by default. Choose exactly what to share; you can revoke it later.
      </p>
      <div className="form-row">
        <label>
          Therapist username
          <input value={therapist} onChange={(e) => setTherapist(e.target.value)} required minLength={3} />
        </label>
        <label>
          From
          <input type="date" value={period.start} max={period.end} onChange={(e) => setPeriod({ ...period, start: e.target.value })} />
        </label>
        <label>
          To
          <input type="date" value={period.end} min={period.start} onChange={(e) => setPeriod({ ...period, end: e.target.value })} />
        </label>
      </div>

      <fieldset className="share-options">
        <legend>Select insights to share</legend>
        {OPTIONS.map((o) => (
          <label key={o.type} className={`share-option ${selected.includes(o.type) ? "on" : ""}`}>
            <input type="checkbox" checked={selected.includes(o.type)} onChange={() => toggle(selected, setSelected, o.type)} />
            <span>
              <strong>{o.label}</strong>
              <span className="muted small">{o.hint}</span>
              {o.type === "emotion_trends" && preview("emotion_trends") && (
                <span className="small">Preview: dominant {preview("emotion_trends").dominant_emotion || "none"}, {preview("emotion_trends").total_entries} entries</span>
              )}
              {o.type === "recurring_themes" && preview("recurring_themes") && (
                <span className="small">Preview: {preview("recurring_themes").themes.map((t) => t.theme).join(", ") || "no themes"}</span>
              )}
            </span>
          </label>
        ))}
      </fieldset>
      {candidates.loading && <Loading label="Preparing previews" />}
      {preview("emotion_trends")?.contains_demo_results && <DemoBanner compact>Shared trends will be marked as including demo results.</DemoBanner>}

      {selected.includes("journal_entry") && (
        <fieldset className="entry-pick">
          <legend>Entries to include (full text will be visible to the therapist)</legend>
          {candidates.data?.shareable_entries.length === 0 && <p className="muted">No entries in this period.</p>}
          {candidates.data?.shareable_entries.map((e) => (
            <label key={e.id} className="check">
              <input type="checkbox" checked={entryIds.includes(e.id)} onChange={() => toggle(entryIds, setEntryIds, e.id)} />
              {formatDate(e.created_at)} · {e.title || `Entry #${e.id}`} <EmotionBadge emotion={e.primary_emotion} size="sm" />
            </label>
          ))}
        </fieldset>
      )}

      <label>
        Note for your therapist (optional, user-written)
        <textarea rows={3} value={note} maxLength={2000} onChange={(e) => setNote(e.target.value)} />
      </label>
      <label className="check confirm">
        <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} />
        I confirm I want to share the selected information with <strong>{therapist || "this therapist"}</strong>.
        Nothing else from my journal will be shared.
      </label>
      <ErrorNotice message={error || candidates.error} />
      {done && <p className="saved-note">{done}</p>}
      <button className="btn-primary" disabled={busy}>{busy ? "Sharing" : "Share selected insights"}</button>
    </form>
  );
}

function UserView() {
  const shares = useAsync(() => api.sharedInsights());
  const [error, setError] = useState("");
  const revoke = async (id) => {
    if (!window.confirm("Revoke access to this shared insight?")) return;
    try {
      await api.revokeInsight(id);
      shares.reload();
    } catch (err) {
      setError(errorMessage(err));
    }
  };
  return (
    <div>
      <PageHeader title="Sharing" lede="Private by default. You decide what a therapist sees." />
      <ShareForm onShared={shares.reload} />
      <h2 className="section-title">What you have shared</h2>
      <ErrorNotice message={error || shares.error} />
      {shares.loading && <Loading />}
      {shares.data?.length === 0 && <EmptyState title="You haven't shared anything" />}
      {shares.data?.map((insight) => (
        <div key={insight.id} className="shared-wrap">
          <SharedInsightView insight={insight} perspective="user" />
          {!insight.revoked && <button className="btn-quiet danger" onClick={() => revoke(insight.id)}>Revoke access</button>}
        </div>
      ))}
    </div>
  );
}

export default function SharedInsights() {
  const { isTherapist } = useAuth();
  return isTherapist ? <TherapistView /> : <UserView />;
}
