export default function CrisisResources({ resources = [], message }) {
  return (
    <section className="crisis" role="alert">
      <h3>You deserve support right now</h3>
      <p>
        {message ||
          "If you are in immediate danger or thinking about harming yourself, please contact emergency services or a crisis line now."}
      </p>
      {resources.length > 0 && (
        <ul>
          {resources.map((r) => (
            <li key={r.name}>
              <span className="crisis-name">{r.name}</span>
              <span className="crisis-region">{r.region}</span>
              <span className="crisis-contact">{r.contact}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="crisis-foot">EmotiTrack is an AI tool, not a crisis service.</p>
    </section>
  );
}
