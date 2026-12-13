import { demoTargets, hero } from '../data/content';
import RingStage from './RingStage';

export default function Hero() {
  return (
    <section className="hero" id="top">
      <div className="container hero-grid">
        <div className="hero-copy">
          <h1 className="hero-title">
            {hero.titleLines.map((line, i) => (
              <span className="hero-line" style={{ animationDelay: `${120 + i * 140}ms` }} key={line}>
                {line}
              </span>
            ))}
          </h1>
          <p className="hero-lead">{hero.lead}</p>
          <div className="hero-actions">
            <a className="btn btn-primary" href={hero.primary.href}>
              {hero.primary.label}
            </a>
            <a className="btn btn-ghost" href={hero.secondary.href}>
              {hero.secondary.label}
            </a>
          </div>
          <p className="hero-note">{hero.note}</p>
        </div>
        <RingStage />
      </div>

      <div className="container">
        <dl className="targets" aria-label="Demo targets from the product brief">
          {demoTargets.map((t) => (
            <div className="target" key={t.label}>
              <dt>
                <span className="target-value">{t.value}</span>
                <span className="target-label">{t.label}</span>
              </dt>
              <dd>{t.note}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}
