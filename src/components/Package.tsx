import type { CSSProperties } from 'react';
import { pkg } from '../data/content';
import { useScrollVar } from '../hooks/useScrollVar';

export default function Package() {
  const ref = useScrollVar<HTMLElement>('pass');

  return (
    <section className="section package" id="package" ref={ref}>
      <div className="container package-grid">
        <div className="package-copy">
          <h2>{pkg.title}</h2>
          <p className="lead">{pkg.lead}</p>
          <dl className="package-list">
            {pkg.sheets.map((s) => (
              <div key={s.name}>
                <dt>{s.name}</dt>
                <dd>{s.detail}</dd>
              </div>
            ))}
          </dl>
          <ul className="plain-list">
            {pkg.facts.map((f) => (
              <li key={f}>{f}</li>
            ))}
          </ul>
        </div>

        <div className="package-stage" aria-hidden="true">
          <div className="package-stack">
            {pkg.sheets.map((s, i) => (
              <div className="sheet" style={{ '--i': i } as CSSProperties} key={s.name}>
                <span className="sheet-name">{s.name}</span>
                <span className="sheet-lines" />
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
