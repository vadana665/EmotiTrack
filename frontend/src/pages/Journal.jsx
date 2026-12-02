import { useState } from "react";
import AnalysisResult from "../components/AnalysisResult";
import { ErrorNotice, Loading } from "../components/Feedback";
import PageHeader from "../components/PageHeader";
import { api, errorMessage } from "../services/api";

const PROMPTS = [
  "What took up most of your attention today?",
  "When did you feel most at ease, and when least?",
  "Is there something you keep coming back to this week?",
];

export default function Journal() {
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [savedOnly, setSavedOnly] = useState(false);
  const words = content.trim() ? content.trim().split(/\s+/).length : 0;

  const run = async (analyze) => {
    if (!content.trim()) {
      setError("Write something first. Empty entries can't be saved.");
      return;
    }
    setBusy(analyze ? "Analysing your entry" : "Saving");
    setError("");
    setResult(null);
    setSavedOnly(false);
    try {
      if (analyze) {
        setResult(await api.analyze({ text: content, title: title || null, save: true }));
      } else {
        await api.createEntry({ content, title: title || null, analyze: false });
        setSavedOnly(true);
      }
      setContent("");
      setTitle("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy("");
    }
  };

  return (
    <div>
      <PageHeader title="Write" lede="Your entry is private. Only you can read it unless you choose to share it." />
      <section className="editor">
        <input className="editor-title" placeholder="Title (optional)" value={title} maxLength={200}
          onChange={(e) => setTitle(e.target.value)} />
        <textarea className="editor-body" value={content} maxLength={10000} onChange={(e) => setContent(e.target.value)}
          placeholder={PROMPTS[new Date().getDate() % PROMPTS.length]} rows={12} />
        <div className="editor-foot">
          <span className="muted small">{words} words</span>
          <div className="editor-actions">
            <button className="btn-quiet" disabled={!!busy} onClick={() => run(false)}>Save only</button>
            <button className="btn-primary" disabled={!!busy} onClick={() => run(true)}>Save and analyse</button>
          </div>
        </div>
      </section>
      <ErrorNotice message={error} />
      {busy && <Loading label={busy} />}
      {savedOnly && <p className="saved-note">Saved. You can analyse it later from your history.</p>}
      <AnalysisResult result={result} />
    </div>
  );
}
