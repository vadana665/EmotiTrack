import { useEffect, useRef, useState } from "react";
import CrisisResources from "../components/CrisisResources";
import { ErrorNotice } from "../components/Feedback";
import PageHeader from "../components/PageHeader";
import { api, errorMessage } from "../services/api";

const STARTERS = [
  "How can journaling help when I feel stressed?",
  "Tips for sleeping better before exams?",
  "What does my recent pattern suggest I try?",
];

export default function Chat() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [usePatterns, setUsePatterns] = useState(true);
  const endRef = useRef(null);

  useEffect(() => endRef.current?.scrollIntoView({ behavior: "smooth" }), [messages, busy]);

  const send = async (text) => {
    const message = (text ?? input).trim();
    if (!message || busy) return;
    const history = messages.slice(-10).map((m) => ({ role: m.role, content: m.content }));
    setMessages((m) => [...m, { role: "user", content: message }]);
    setInput("");
    setBusy(true);
    setError("");
    try {
      const res = await api.chat(message, history, usePatterns);
      setMessages((m) => [...m, { role: "assistant", content: res.reply, meta: res }]);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="chat-page">
      <PageHeader title="Assistant"
        lede="An AI guide grounded in a small wellbeing knowledge base. It is not a therapist and cannot diagnose." />
      <div className="chat-window">
        {messages.length === 0 && (
          <div className="starters">
            {STARTERS.map((s) => (
              <button key={s} className="starter" onClick={() => send(s)}>{s}</button>
            ))}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`bubble ${m.role}`}>
            {m.meta?.mode === "safety" ? (
              <CrisisResources resources={m.meta.crisis_resources} message={m.content} />
            ) : (
              <div className="bubble-text">{m.content}</div>
            )}
            {m.meta && (
              <div className="bubble-meta">
                {m.meta.mode === "retrieval_only" && <span className="tag-demo">{m.meta.notice || "Retrieval only"}</span>}
                {m.meta.mode === "llm" && <span className="source-tag">AI-generated</span>}
                {m.meta.sources?.length > 0 && (
                  <span className="sources">
                    Sources: {m.meta.sources.map((s) => (s.url ? <a key={s.title} href={s.url} target="_blank" rel="noreferrer">{s.title}</a> : <span key={s.title}>{s.title}</span>))}
                  </span>
                )}
                {m.meta.mode !== "safety" && m.meta.crisis_resources?.length > 0 && (
                  <CrisisResources resources={m.meta.crisis_resources} />
                )}
              </div>
            )}
          </div>
        ))}
        {busy && <div className="bubble assistant typing"><span /><span /><span /></div>}
        <div ref={endRef} />
      </div>
      <ErrorNotice message={error} />
      <form className="chat-input" onSubmit={(e) => { e.preventDefault(); send(); }}>
        <textarea rows={2} value={input} maxLength={2000} placeholder="Ask about emotions, stress, sleep, journaling…"
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); } }} />
        <button className="btn-primary" disabled={busy || !input.trim()}>Send</button>
      </form>
      <label className="check small">
        <input type="checkbox" checked={usePatterns} onChange={(e) => setUsePatterns(e.target.checked)} />
        Let the assistant use my aggregated emotion patterns (never raw journal text)
      </label>
      <p className="disclaimer">
        Responses are informational and may contain errors. In a crisis, contact local emergency services or a crisis line.
      </p>
    </div>
  );
}
