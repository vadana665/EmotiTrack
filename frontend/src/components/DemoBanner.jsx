/** Shown whenever a result was simulated. Demo output is never presented as a real model prediction. */
export default function DemoBanner({ children, compact = false }) {
  return (
    <div className={`demo-banner ${compact ? "demo-compact" : ""}`} role="note">
      <strong>Demo Mode</strong>
      <span>
        {children ||
          "This result is a demonstration because the configured fine-tuned model is unavailable. It is not a BERT prediction."}
      </span>
    </div>
  );
}
