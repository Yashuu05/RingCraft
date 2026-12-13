import { problem } from '../data/content';
import { useActiveItem } from '../hooks/useActiveItem';
import { useScrollVar } from '../hooks/useScrollVar';

export default function Problem() {
  const { active, register } = useActiveItem(problem.items.length);
  const listRef = useScrollVar<HTMLUListElement>('pass');

  return (
    <section className="section section--mist" id="problem">
      <div className="container problem-grid">
        <div className="problem-aside">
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
          <ul className="problem-list" ref={listRef}>
            {problem.items.map((item, i) => (
              <li
                key={item.title}
                data-index={i}
                ref={register(i)}
                className={`problem-row${i === active ? ' is-active' : ''}`}
              >
                <h3>{item.title}</h3>
                <p>{item.body}</p>
              </li>
            ))}
          </ul>
          <p className="problem-bridge">{problem.bridge}</p>
        </div>
      </div>
    </section>
  );
}
