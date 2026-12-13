import { safety } from '../data/content';

export default function Safety() {
  return (
    <section className="section section--mist" id="safety">
      <div className="container">
        <header className="section-head">
          <h2>{safety.title}</h2>
          <p className="lead">{safety.lead}</p>
        </header>

        <div className="gate-diagram">
          <div className="node node--planner">
            <span className="node-tag">{safety.planner.tag}</span>
            <h3>{safety.planner.title}</h3>
            <p>{safety.planner.body}</p>
          </div>

          <div className="wire" aria-hidden="true">
            <span className="wire-line" />
            <span className="wire-label">proposes a step</span>
          </div>

          <div className="node node--enforcer">
            <span className="node-tag">{safety.enforcer.tag}</span>
            <h3>{safety.enforcer.title}</h3>
            <p>{safety.enforcer.body}</p>
          </div>

          <div className="wire wire--fan" aria-hidden="true">
            <span className="wire-line" />
          </div>

          <ul className="outcomes">
            {safety.outcomes.map((o) => (
              <li key={o.kind} className={`outcome outcome--${o.kind}`}>
                <h3>{o.title}</h3>
                <p>{o.body}</p>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
