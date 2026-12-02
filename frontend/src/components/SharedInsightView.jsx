import EmotionBadge from "./EmotionBadge";
import { formatDate, pct } from "../utils";

function SectionBody({ section }) {
  const d = section.data;
  switch (section.type) {
    case "emotion_trends":
      return (
        <>
          <p>Dominant emotion: <EmotionBadge emotion={d.dominant_emotion} size="sm" /> across {d.total_entries} entries.</p>
          <p>{d.top_emotions.map((t) => `${t.emotion} ${pct(t.share)}`).join(" · ")}</p>
          <p className="muted">{d.change_summary}</p>
          {d.contains_demo_results && <p className="tag-demo">Includes demo-heuristic results</p>}
        </>
      );
    case "recurring_themes":
      return (
        <>
          {d.themes.length ? (
            <ul className="theme-list">
              {d.themes.map((t) => (
                <li key={t.theme}>
                  <span className="theme-name">{t.theme}</span>
                  <span className="muted small">{t.frequency} entries · {t.associated_emotions.join(", ")}</span>
                </li>
              ))}
            </ul>
          ) : <p className="muted">No recurring themes in this period.</p>}
          <p className="muted small">{d.note} Method: {d.method}.</p>
        </>
      );
    case "weekly_summary":
      return (
        <>
          <p>{d.summary}</p>
          {d.weeks.length > 0 && (
            <table className="table compact">
              <thead><tr><th>Week of</th><th>Entries</th><th>Dominant</th></tr></thead>
              <tbody>
                {d.weeks.map((w) => (
                  <tr key={w.week_start}><td>{formatDate(w.week_start)}</td><td>{w.entries}</td><td>{w.dominant || "Neutral"}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      );
    case "journal_entry":
      return (<><p className="muted small">Written {formatDate(d.date)}</p><div className="entry-text">{d.content}</div></>);
    case "user_note":
      return <div className="entry-text">{d.text}</div>;
    default:
      return <pre>{JSON.stringify(d, null, 2)}</pre>;
  }
}

/** One shared insight, clearly separating AI-generated sections from user-written content. */
export default function SharedInsightView({ insight, perspective }) {
  return (
    <article className={`shared ${insight.revoked ? "revoked" : ""}`}>
      <header>
        <h3>{insight.title}</h3>
        <p className="muted small">
          {perspective === "therapist" ? `From ${insight.owner_username}` : `Shared with ${insight.therapist_username}`}
          {" · "}Period: {formatDate(insight.period_start)} to {formatDate(insight.period_end)}
          {" · "}Shared {formatDate(insight.shared_at)}
          {insight.revoked && " · Revoked"}
        </p>
      </header>
      {insight.content.map((section, i) => (
        <section key={i} className={`shared-section ${section.source}`}>
          <div className="shared-section-head">
            <h4>{section.title}</h4>
            <span className={`source-tag ${section.source}`}>
              {section.source === "ai_generated" ? "AI-generated insight" : "User-written content"}
            </span>
          </div>
          <SectionBody section={section} />
          <p className="muted small">{section.label}</p>
        </section>
      ))}
    </article>
  );
}
