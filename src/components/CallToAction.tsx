import { cta } from '../data/content';

export default function CallToAction() {
  return (
    <section className="cta">
      <div className="container cta-inner">
        <h2>{cta.title}</h2>
        <p>{cta.body}</p>
        <div className="hero-actions">
          <a className="btn btn-light" href={cta.primary.href}>
            {cta.primary.label}
          </a>
          <a className="btn btn-outline-light" href={cta.secondary.href}>
            {cta.secondary.label}
          </a>
        </div>
      </div>
    </section>
  );
}
