import { useAuth } from "../context/AuthContext";
import PageHeader from "../components/PageHeader";
import { useHealth } from "../hooks/useHealth";
import { formatDate } from "../utils";

export default function Profile() {
  const { user, logout, isTherapist } = useAuth();
  const health = useHealth();
  const ai = health?.dependencies?.ai;
  return (
    <div>
      <PageHeader title="Profile" />
      <section className="panel">
        <dl className="facts">
          <dt>Username</dt><dd>{user.username}</dd>
          <dt>Email</dt><dd>{user.email}</dd>
          <dt>Account</dt><dd>{isTherapist ? "Therapist" : "Journal user"}</dd>
          <dt>Member since</dt><dd>{formatDate(user.created_at)}</dd>
        </dl>
        <button className="btn-quiet" onClick={logout}>Log out</button>
      </section>
      <section className="panel">
        <h2>Your privacy</h2>
        {isTherapist ? (
          <p>You can view only insights that users explicitly share with you. You cannot browse journals, and a user can revoke access at any time.</p>
        ) : (
          <ul className="recs">
            <li>Your journal entries are private and visible only to you.</li>
            <li>Nothing is shared with a therapist unless you select it and confirm.</li>
            <li>Journal text is never sent to the vector database. The assistant receives only aggregated emotion patterns, and only if you allow it.</li>
            <li>Deleting an entry removes it and its analysis.</li>
          </ul>
        )}
      </section>
      {ai && typeof ai === "object" && (
        <section className="panel">
          <h2>System status</h2>
          <dl className="facts">
            <dt>Emotion model</dt><dd>{ai.emotion_model.mode === "demo" ? "Demo heuristic (not BERT)" : ai.emotion_model.name}</dd>
            <dt>Theme embeddings</dt><dd>{ai.trigger_embeddings.name}{ai.trigger_embeddings.semantic ? "" : " (lexical demo fallback)"}</dd>
            <dt>Knowledge base</dt><dd>{ai.rag.vector_store} · {ai.rag.embeddings}</dd>
            <dt>Language model</dt><dd>{ai.llm.configured ? ai.llm.model : "Not configured (retrieval-only replies)"}</dd>
          </dl>
        </section>
      )}
      <p className="disclaimer">
        EmotiTrack is not a diagnostic or medical tool. For clinical concerns, consult a qualified mental-health professional.
      </p>
    </div>
  );
}
