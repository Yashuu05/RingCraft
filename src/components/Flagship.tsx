import { useState } from 'react';
import { flagship } from '../data/content';

type LayoutId = 'authored' | 'mutated';

export default function Flagship() {
  const [layout, setLayout] = useState<LayoutId>('authored');
  const current = flagship.layouts[layout];

  return (
    <section className="section" id="flagship">
      <div className="container">
        <header className="section-head">
          <h2>{flagship.title}</h2>
          <p className="lead">{flagship.lead}</p>
        </header>

        <div className="flagship-grid">
          <div className="flagship-demo">
            <div className="seg" role="group" aria-label="Folder layout">
              {flagship.toggles.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  aria-pressed={layout === t.id}
                  onClick={() => setLayout(t.id as LayoutId)}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <ul className="tree" key={layout}>
              {current.rows.map((row, i) => (
                <li
                  key={`${row.name}-${i}`}
                  className={`tree-row tree-${row.kind}${row.state ? ` is-${row.state}` : ''}`}
                  style={{ paddingLeft: `${row.depth * 1.6}rem`, animationDelay: `${i * 50}ms` }}
                >
                  <span className="tree-name">{row.name}</span>
                  {row.note && <span className="tree-note">{row.note}</span>}
                </li>
              ))}
            </ul>

            <p className="tree-explain">{current.note}</p>
            <p className="caption">{flagship.caption}</p>
          </div>

          <dl className="facts">
            {flagship.facts.map((f) => (
              <div key={f.title}>
                <dt>{f.title}</dt>
                <dd>{f.body}</dd>
              </div>
            ))}
          </dl>
        </div>
      </div>
    </section>
  );
}
