import { useState } from 'react';
import { languages } from '../data/content';

export default function Languages() {
  const [hover, setHover] = useState<number | null>(null);

  return (
    <section className="section section--mist" id="languages">
      <div className="container languages-grid">
        <div>
          <h2>{languages.title}</h2>
          <p className="lead">{languages.lead}</p>
        </div>

        <figure className="log">
          <div className="log-head">
            <span>{languages.columns.en}</span>
            <span lang="hi">{languages.columns.hi}</span>
          </div>
          <ul className="log-rows">
            {languages.entries.map((entry, i) => (
              <li
                key={entry.en}
                className={hover === i ? 'is-hover' : ''}
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
                onFocus={() => setHover(i)}
                onBlur={() => setHover(null)}
                tabIndex={0}
              >
                <p>
                  <time>{entry.time}</time>
                  {entry.en}
                </p>
                <p lang="hi">{entry.hi}</p>
              </li>
            ))}
          </ul>
          <figcaption>{languages.caption}</figcaption>
        </figure>
      </div>
    </section>
  );
}
