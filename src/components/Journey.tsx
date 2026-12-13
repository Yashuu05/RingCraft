import { journey } from '../data/content';
import { useActiveItem } from '../hooks/useActiveItem';
import JourneyPanel from './JourneyPanels';

export default function Journey() {
  const { active, register } = useActiveItem(journey.steps.length);

  return (
    <section className="section" id="journey">
      <div className="container">
        <header className="section-head">
          <h2>{journey.title}</h2>
          <p className="lead">{journey.lead}</p>
        </header>

        <div className="journey-grid">
          <ol className="journey-steps">
            {journey.steps.map((step, i) => (
              <li
                key={step.id}
                data-index={i}
                ref={register(i)}
                className={`journey-step${i === active ? ' is-active' : ''}`}
              >
                <span className="journey-count">{i + 1}</span>
                <div>
                  <h3>{step.title}</h3>
                  <p>{step.body}</p>
                  <div className="journey-inline">
                    <JourneyPanel id={step.id} />
                  </div>
                </div>
              </li>
            ))}
          </ol>

          <div className="journey-sticky" aria-live="polite">
            <div className="journey-stage" key={journey.steps[active].id}>
              <JourneyPanel id={journey.steps[active].id} />
            </div>
            <div className="journey-dots" aria-hidden="true">
              {journey.steps.map((step, i) => (
                <span key={step.id} className={i === active ? 'is-active' : ''} />
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
