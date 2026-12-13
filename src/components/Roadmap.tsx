import { roadmap } from '../data/content';

export default function Roadmap() {
  return (
    <section className="section section--mist" id="roadmap">
      <div className="container">
        <header className="section-head">
          <h2>{roadmap.title}</h2>
          <p className="lead">{roadmap.lead}</p>
        </header>

        <div className="roadmap-grid">
          {[roadmap.bonus, roadmap.later].map((group) => (
            <div className="roadmap-group" key={group.title}>
              <h3>{group.title}</h3>
              <ul>
                {group.items.map((item) => (
                  <li key={item.title}>
                    <h4>{item.title}</h4>
                    <p>{item.body}</p>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
