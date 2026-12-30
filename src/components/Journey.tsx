import { useEffect, useRef, useState } from 'react';
import { journey } from '../data/content';
import { useActiveItem } from '../hooks/useActiveItem';
import { useScrollReveal } from '../hooks/useScrollReveal';
import JourneyPanel from './JourneyPanels';

interface ArrowHeadPose {
  x: number;
  y: number;
  angleDeg: number;
}

export default function Journey() {
  const { active, register } = useActiveItem(journey.steps.length);
  const { ref: revealRef, revealed } = useScrollReveal<HTMLElement>(0.08);
  const stepsListRef = useRef<HTMLOListElement>(null);
  const countRefs = useRef<(HTMLSpanElement | null)[]>([]);
  const activePathRef = useRef<SVGPathElement>(null);

  const [svgBox, setSvgBox] = useState({ width: 0, height: 0 });
  const [pathData, setPathData] = useState('');
  const [pathLength, setPathLength] = useState(0);
  const [progress, setProgress] = useState(0);
  const [arrowPose, setArrowPose] = useState<ArrowHeadPose | null>(null);

  // Build curvy S-curve SVG path connecting each step's .journey-count circle
  useEffect(() => {
    const listEl = stepsListRef.current;
    if (!listEl) return;

    const rebuildPath = () => {
      const listRect = listEl.getBoundingClientRect();
      const centers = countRefs.current
        .map((node) => {
          if (!node) return null;
          const r = node.getBoundingClientRect();
          return {
            x: r.left - listRect.left + r.width / 2,
            y: r.top - listRect.top + r.height / 2,
            r: r.height / 2,
          };
        })
        .filter((c): c is { x: number; y: number; r: number } => c !== null);

      setSvgBox({
        width: Math.max(1, Math.round(listRect.width)),
        height: Math.max(1, Math.round(listRect.height)),
      });

      if (centers.length < 2) {
        setPathData('');
        return;
      }

      const segments: string[] = [];
      for (let i = 0; i < centers.length - 1; i++) {
        const a = centers[i];
        const b = centers[i + 1];
        const startY = a.y + a.r + 6;
        const endY = b.y - b.r - 6;
        if (endY <= startY) continue;

        const spanY = endY - startY;
        const swing = i % 2 === 0 ? -24 : 24;
        const cp1x = a.x + swing;
        const cp1y = startY + spanY * 0.34;
        const cp2x = b.x - swing * 0.9;
        const cp2y = startY + spanY * 0.66;

        if (segments.length === 0) {
          segments.push(`M ${a.x.toFixed(1)} ${startY.toFixed(1)}`);
        } else {
          segments.push(`M ${a.x.toFixed(1)} ${startY.toFixed(1)}`);
        }
        segments.push(
          `C ${cp1x.toFixed(1)} ${cp1y.toFixed(1)}, ${cp2x.toFixed(1)} ${cp2y.toFixed(1)}, ${b.x.toFixed(1)} ${endY.toFixed(1)}`,
        );
      }

      setPathData(segments.join(' '));
    };

    rebuildPath();
    const ro =
      typeof ResizeObserver !== 'undefined' ? new ResizeObserver(rebuildPath) : null;
    ro?.observe(listEl);
    window.addEventListener('resize', rebuildPath, { passive: true });

    return () => {
      ro?.disconnect();
      window.removeEventListener('resize', rebuildPath);
    };
  }, []);

  // Measure total path length once pathData updates
  useEffect(() => {
    const pathEl = activePathRef.current;
    if (!pathEl || !pathData) {
      setPathLength(0);
      return;
    }
    setPathLength(pathEl.getTotalLength());
  }, [pathData]);

  // Scroll-driven path drawing & moving arrowhead along the curve
  useEffect(() => {
    const listEl = stepsListRef.current;
    if (!listEl) return;

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (reduceMotion) {
      setProgress(1);
      return;
    }

    let raf = 0;
    const updateProgress = () => {
      raf = 0;
      const rect = listEl.getBoundingClientRect();
      const vh = window.innerHeight || 800;
      const anchorY = vh * 0.52;
      const totalScrollSpan = Math.max(1, rect.height - vh * 0.35);
      const raw = (anchorY - rect.top) / totalScrollSpan;
      const clamped = Math.max(0.04, Math.min(1, raw));
      setProgress(clamped);
    };

    const onScroll = () => {
      if (!raf) raf = requestAnimationFrame(updateProgress);
    };

    updateProgress();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => {
      window.removeEventListener('scroll', onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [pathLength]);

  // Position and orient the Electric Lime arrowhead at the leading edge
  useEffect(() => {
    const pathEl = activePathRef.current;
    if (!pathEl || pathLength <= 0) {
      setArrowPose(null);
      return;
    }
    const dist = Math.max(2, Math.min(pathLength, pathLength * progress));
    const pt = pathEl.getPointAtLength(dist);
    const prev = pathEl.getPointAtLength(Math.max(0, dist - 4));
    const angleDeg = (Math.atan2(pt.y - prev.y, pt.x - prev.x) * 180) / Math.PI;
    setArrowPose({ x: pt.x, y: pt.y, angleDeg });
  }, [progress, pathLength, pathData]);

  const dashOffset = pathLength > 0 ? pathLength * (1 - progress) : 0;

  return (
    <section
      ref={revealRef}
      className={`section reveal-section${revealed ? ' is-revealed' : ''}`}
      id="how-it-works"
    >
      <div className="container">
        <header className="section-head">
          <p className="eyebrow">How It Works</p>
          <h2>{journey.title}</h2>
          <p className="lead">{journey.lead}</p>
        </header>

        <div className="journey-grid">
          <ol className="journey-steps" ref={stepsListRef}>
            {pathData && svgBox.width > 0 && (
              <svg
                className="journey-curve-svg"
                width={svgBox.width}
                height={svgBox.height}
                viewBox={`0 0 ${svgBox.width} ${svgBox.height}`}
                aria-hidden="true"
              >
                <defs>
                  <filter id="rc-lime-glow" x="-30%" y="-30%" width="160%" height="160%">
                    <feGaussianBlur stdDeviation="2.5" result="blur" />
                    <feMerge>
                      <feMergeNode in="blur" />
                      <feMergeNode in="SourceGraphic" />
                    </feMerge>
                  </filter>
                </defs>
                <path
                  d={pathData}
                  className="journey-curve-track"
                  fill="none"
                />
                <path
                  ref={activePathRef}
                  d={pathData}
                  className="journey-curve-active"
                  fill="none"
                  filter="url(#rc-lime-glow)"
                  style={
                    pathLength > 0
                      ? {
                          strokeDasharray: pathLength,
                          strokeDashoffset: dashOffset,
                        }
                      : undefined
                  }
                />
                {arrowPose && (
                  <g
                    transform={`translate(${arrowPose.x.toFixed(1)}, ${arrowPose.y.toFixed(1)}) rotate(${arrowPose.angleDeg.toFixed(1)})`}
                    className="journey-curve-head"
                  >
                    <path d="M -8 -5.5 L 3 0 L -8 5.5 L -5 0 Z" fill="#C8FF00" />
                  </g>
                )}
              </svg>
            )}

            {journey.steps.map((step, i) => (
              <li
                key={step.id}
                data-index={i}
                ref={register(i)}
                className={`journey-step${i === active ? ' is-active' : ''}`}
              >
                <span
                  className="journey-count"
                  ref={(node) => {
                    countRefs.current[i] = node;
                  }}
                >
                  {i + 1}
                </span>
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
