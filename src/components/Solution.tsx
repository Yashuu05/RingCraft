import { solution } from '../data/content';
import { useScrollReveal } from '../hooks/useScrollReveal';
import { BlockOctagonIcon, LockPauseIcon, ShieldCheckIcon } from './Icons';

export default function Solution() {
  const { ref: revealRef, revealed } = useScrollReveal<HTMLElement>();

  const renderOutcomeIcon = (kind: string) => {
    if (kind === 'run') return <ShieldCheckIcon />;
    if (kind === 'ask') return <LockPauseIcon />;
    return <BlockOctagonIcon />;
  };

  return (
    <section
      ref={revealRef}
      className={`section reveal-section${revealed ? ' is-revealed' : ''}`}
      id="solution"
    >
      <div className="container">
        <header className="section-head">
          <p className="eyebrow">The Solution</p>
          <h2>{solution.title}</h2>
          <p className="lead">{solution.lead}</p>
        </header>

        <ol className="solution-flow" aria-label="RingCraft workflow architecture">
          {solution.stages.map((stage) => (
            <li key={stage.step} className="flow-stage">
              <div className="flow-stage-top">
                <span className="flow-step">{stage.step}</span>
                <span className="flow-tag">{stage.tag}</span>
              </div>
              <h3>{stage.title}</h3>
              <p>{stage.body}</p>
            </li>
          ))}
        </ol>

        <ul className="outcomes solution-outcomes" aria-label="Deterministic policy outcomes">
          {solution.outcomes.map((o) => (
            <li key={o.kind} className={`outcome outcome--${o.kind}`}>
              <span className="outcome-icon">{renderOutcomeIcon(o.kind)}</span>
              <h3>{o.title}</h3>
              <p>{o.body}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
