import { problem } from '../data/content';
import { useActiveItem } from '../hooks/useActiveItem';
import { useScrollReveal } from '../hooks/useScrollReveal';

export default function Problem() {
  const { active, register } = useActiveItem(problem.items.length);
  const { ref: revealRef, revealed } = useScrollReveal<HTMLElement>();

  return (
    <section
      ref={revealRef}
      className={`section section--mist reveal-section${revealed ? ' is-revealed' : ''}`}
      id="problem"
    >
      <div className="container problem-grid">
        <div className="problem-aside">
          <p className="eyebrow">The Problem</p>
          <h2>{problem.title}</h2>
          <p className="lead">{problem.lead}</p>
          <figure className="stat">
            <p className="stat-value">{problem.stat.value}</p>
            <figcaption>
              {problem.stat.label}
              <span className="stat-source">{problem.stat.source}</span>
            </figcaption>
          </figure>
        </div>

        <div className="problem-main">
          <ul className="problem-list">
            {problem.items.map((item, i) => (
              <li
                key={item.title}
                data-index={i}
                ref={register(i)}
                className={`problem-row${i === active ? ' is-active' : ''}`}
              >
                <span className="problem-num" aria-hidden="true">
                  {item.index}
                </span>
                <div>
                  <h3>{item.title}</h3>
                  <p>{item.body}</p>
                </div>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
