import { useState } from 'react';
import type { CSSProperties } from 'react';
import { flagship, packageFeature, safetyFeature } from '../data/content';
import { useScrollReveal } from '../hooks/useScrollReveal';
import {
  CheckCircleIcon,
  FolderAdaptIcon,
  LockPauseIcon,
  PackageFileIcon,
  UndoIcon,
} from './Icons';

type LayoutId = 'authored' | 'mutated';
type ScenarioId = 'dry-run' | 'hitl' | 'blocked';

export default function Features() {
  const [layout, setLayout] = useState<LayoutId>('authored');
  const [scenarioId, setScenarioId] = useState<ScenarioId>('dry-run');
  const [hoverLog, setHoverLog] = useState<number | null>(null);
  const { ref: revealRef, revealed } = useScrollReveal<HTMLElement>(0.08);

  const currentLayout = flagship.layouts[layout];
  const currentScenario =
    safetyFeature.scenarios.find((s) => s.id === scenarioId) ?? safetyFeature.scenarios[0];

  return (
    <section
      ref={revealRef}
      className={`section section--mist reveal-section${revealed ? ' is-revealed' : ''}`}
      id="features"
    >
      <div className="container">
        <header className="section-head">
          <p className="eyebrow">Core Capabilities</p>
          <h2>Three pillars built into every workflow</h2>
          <p className="lead">
            Every RingCraft workflow combines adaptive folder resolution, deterministic safety
            gates, and single-file bilingual portability.
          </p>
        </header>

        <div className="features-stack">
          {/* Feature 1: Adaptive Planning */}
          <article className="feature-block feature-block--adaptive" id="feature-adaptive">
            <div className="feature-copy">
              <p className="feature-eyebrow">
                <FolderAdaptIcon />
                <span>{flagship.eyebrow}</span>
              </p>
              <h3>{flagship.title}</h3>
              <p className="feature-lead">{flagship.lead}</p>
              <dl className="feature-meta">
                <div>
                  <dt>Problem addressed</dt>
                  <dd>{flagship.problem}</dd>
                </div>
                <div>
                  <dt>Practical benefit</dt>
                  <dd>{flagship.benefit}</dd>
                </div>
              </dl>
            </div>

            <div className="feature-visual flagship-demo">
              <div className="seg" role="group" aria-label="Folder layout comparison">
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
                {currentLayout.rows.map((row, i) => (
                  <li
                    key={`${row.name}-${i}`}
                    className={`tree-row tree-${row.kind}${row.state ? ` is-${row.state}` : ''}`}
                    style={{ paddingLeft: `${row.depth * 1.5}rem`, animationDelay: `${i * 45}ms` }}
                  >
                    <span className="tree-name">{row.name}</span>
                    {row.note && <span className="tree-note">{row.note}</span>}
                  </li>
                ))}
              </ul>
              <p className="tree-explain">{currentLayout.note}</p>
            </div>
          </article>

          {/* Feature 2: Dry-Run, Approvals & Rollback */}
          <article className="feature-block feature-block--safety" id="feature-safety">
            <div className="feature-visual safety-console">
              <div className="seg" role="group" aria-label="Safety gate state">
                {safetyFeature.scenarios.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    aria-pressed={scenarioId === s.id}
                    onClick={() => setScenarioId(s.id as ScenarioId)}
                  >
                    {s.label}
                  </button>
                ))}
              </div>

              <div className="console-panel" key={currentScenario.id}>
                <div className="console-head">
                  <span className={`console-badge is-${currentScenario.tone}`}>
                    {currentScenario.status}
                  </span>
                  <span className="console-undo">
                    <UndoIcon />
                    <span>Reverse-order rollback ready</span>
                  </span>
                </div>
                <p className="console-summary">{currentScenario.summary}</p>
                <ul className="console-rows">
                  {currentScenario.rows.map((r) => (
                    <li key={r.action + r.target}>
                      <code>{r.action}</code>
                      <span className="console-target">{r.target}</span>
                      <span className="console-pill">{r.badge}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="feature-copy">
              <p className="feature-eyebrow">
                <LockPauseIcon />
                <span>{safetyFeature.eyebrow}</span>
              </p>
              <h3>{safetyFeature.title}</h3>
              <p className="feature-lead">{safetyFeature.lead}</p>
              <dl className="feature-meta">
                <div>
                  <dt>Problem addressed</dt>
                  <dd>{safetyFeature.problem}</dd>
                </div>
                <div>
                  <dt>Practical benefit</dt>
                  <dd>{safetyFeature.benefit}</dd>
                </div>
              </dl>
            </div>
          </article>

          {/* Feature 3: One-File Packaging & Bilingual Reports */}
          <article className="feature-block feature-block--package" id="feature-package">
            <div className="feature-copy">
              <p className="feature-eyebrow">
                <PackageFileIcon />
                <span>{packageFeature.eyebrow}</span>
              </p>
              <h3>{packageFeature.title}</h3>
              <p className="feature-lead">{packageFeature.lead}</p>

              <dl className="package-list">
                {packageFeature.sheets.map((s) => (
                  <div key={s.name}>
                    <dt>{s.name}</dt>
                    <dd>{s.detail}</dd>
                  </div>
                ))}
              </dl>

              <dl className="feature-meta">
                <div>
                  <dt>Problem addressed</dt>
                  <dd>{packageFeature.problem}</dd>
                </div>
                <div>
                  <dt>Practical benefit</dt>
                  <dd>{packageFeature.benefit}</dd>
                </div>
              </dl>
            </div>

            <div className="feature-visual feature-bundle-visual">
              <div className="bundle-chips" aria-label="Included bundle guarantees">
                <span>
                  <CheckCircleIcon />
                  SHA-256 verified
                </span>
                <span>
                  <CheckCircleIcon />
                  Zero hardcoded paths
                </span>
                <span>
                  <CheckCircleIcon />
                  Fresh consent required
                </span>
              </div>

              <figure className="log">
                <div className="log-head">
                  <span>{packageFeature.columns.en}</span>
                  <span lang="hi">{packageFeature.columns.hi}</span>
                </div>
                <ul className="log-rows">
                  {packageFeature.entries.map((entry, i) => (
                    <li
                      key={entry.en}
                      className={hoverLog === i ? 'is-hover' : ''}
                      onMouseEnter={() => setHoverLog(i)}
                      onMouseLeave={() => setHoverLog(null)}
                      onFocus={() => setHoverLog(i)}
                      onBlur={() => setHoverLog(null)}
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
              </figure>

              <div className="mini-stack" aria-hidden="true">
                {packageFeature.sheets.map((s, i) => (
                  <span key={s.name} className="mini-sheet" style={{ '--i': i } as CSSProperties}>
                    {s.name}
                  </span>
                ))}
              </div>
            </div>
          </article>
        </div>
      </div>
    </section>
  );
}
