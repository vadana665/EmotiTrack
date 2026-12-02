import { useState } from "react";
import { Link } from "react-router-dom";
import EmotionBadge from "../components/EmotionBadge";
import { EmptyState, ErrorNotice, Loading } from "../components/Feedback";
import PageHeader from "../components/PageHeader";
import { colorFor } from "../constants/emotions";
import { useAsync } from "../hooks/useAsync";
import { api, errorMessage } from "../services/api";
import { formatDate } from "../utils";

const PAGE = 20;

export default function JournalHistory() {
  const [offset, setOffset] = useState(0);
  const [actionError, setActionError] = useState("");
  const { data, error, loading, reload } = useAsync(() => api.listEntries(PAGE, offset), [offset]);

  const remove = async (id) => {
    if (!window.confirm("Delete this entry and its analysis permanently?")) return;
    try {
      await api.deleteEntry(id);
      reload();
    } catch (err) {
      setActionError(errorMessage(err));
    }
  };

  return (
    <div>
      <PageHeader title="History" lede="Every entry you've written, newest first."
        actions={<Link className="btn-primary" to="/journal/new">New entry</Link>} />
      <ErrorNotice message={error || actionError} onRetry={error ? reload : undefined} />
      {loading && <Loading />}
      {data && data.total === 0 && (
        <EmptyState title="No entries yet"><p>Your journal history will appear here.</p></EmptyState>
      )}
      {data && data.items.length > 0 && (
        <ol className="history">
          {data.items.map((entry) => (
            <li key={entry.id} className="history-item" style={{ "--emo": colorFor(entry.analysis?.primary_emotion) }}>
              <div className="history-date">{formatDate(entry.created_at)}</div>
              <div className="history-body">
                <Link to={`/journal/${entry.id}`} className="history-title">{entry.title || "Untitled entry"}</Link>
                <p className="history-excerpt">{entry.content.slice(0, 180)}{entry.content.length > 180 ? "…" : ""}</p>
                <div className="history-meta">
                  <EmotionBadge emotion={entry.analysis?.primary_emotion} confidence={entry.analysis?.confidence} size="sm" />
                  {entry.analysis?.is_demo && <span className="tag-demo">demo result</span>}
                </div>
              </div>
              <button className="btn-quiet danger" onClick={() => remove(entry.id)} aria-label={`Delete entry ${entry.id}`}>
                Delete
              </button>
            </li>
          ))}
        </ol>
      )}
      {data && data.total > PAGE && (
        <div className="pager">
          <button className="btn-quiet" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>Newer</button>
          <span className="muted small">{offset + 1}–{Math.min(offset + PAGE, data.total)} of {data.total}</span>
          <button className="btn-quiet" disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>Older</button>
        </div>
      )}
    </div>
  );
}
