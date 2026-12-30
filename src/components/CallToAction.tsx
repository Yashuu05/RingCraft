import { cta } from '../data/content';
import { useScrollReveal } from '../hooks/useScrollReveal';
import { ArrowRightIcon, GitHubIcon } from './Icons';

export default function CallToAction() {
  const { ref: revealRef, revealed } = useScrollReveal<HTMLElement>();

  return (
    <section
      ref={revealRef}
      className={`cta reveal-section${revealed ? ' is-revealed' : ''}`}
      id="get-started"
    >
      <div className="container cta-inner">
        <div>
          <p className="eyebrow cta-eyebrow">Get Started</p>
          <h2>{cta.title}</h2>
          <p>{cta.body}</p>
        </div>
        <div className="cta-actions">
          <a
            className="btn btn-light"
            href={cta.primary.href}
            target="_blank"
            rel="noopener noreferrer"
          >
            <GitHubIcon className="btn-icon-left" />
            {cta.primary.label}
            <ArrowRightIcon className="btn-icon" />
          </a>
          <a className="btn btn-outline-light" href={cta.secondary.href}>
            {cta.secondary.label}
          </a>
        </div>
      </div>
    </section>
  );
}
