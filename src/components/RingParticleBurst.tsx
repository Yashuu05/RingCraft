import { useEffect, useRef } from 'react';

interface Particle {
  angle: number;
  progress: number;
  speed: number;
  size: number;
  color: string;
  wobbleAmp: number;
  wobbleFreq: number;
  phase: number;
}

export interface RingParticleBurstProps {
  /** Triggers a more pronounced radial dispersion on hover. */
  burst?: boolean;
  /** Normalized horizontal pointer offset (-1 to 1). */
  pointerX?: number;
  className?: string;
}

const PARTICLE_COUNT = 76;
const LIME = '#C8FF00';
const NEUTRALS = ['#F5F3EF', '#8C8F8E', '#D5D2CA'];

function buildParticles(): Particle[] {
  return Array.from({ length: PARTICLE_COUNT }, (_, i) => {
    const angle = (i * 2.399963) % (Math.PI * 2);
    const isLime = i % 4 === 0;
    return {
      angle,
      progress: (i / PARTICLE_COUNT) % 1,
      speed: 0.0024 + (i % 6) * 0.00055,
      size: isLime ? 3.5 : i % 3 === 0 ? 3 : 2,
      color: isLime ? LIME : NEUTRALS[i % NEUTRALS.length],
      wobbleAmp: 0.025 + (i % 5) * 0.012,
      wobbleFreq: 2 + (i % 4),
      phase: i * 0.7,
    };
  });
}

/**
 * Isolated radial particle dispersion canvas for the RingCraft ring visual.
 * Uses Electric Lime (#C8FF00) accents and restrained neutral tones,
 * intensifies cleanly on hover, and respects prefers-reduced-motion.
 */
export default function RingParticleBurst({
  burst = false,
  pointerX = 0,
  className = '',
}: RingParticleBurstProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const burstRef = useRef(burst);
  const pointerXRef = useRef(pointerX);

  burstRef.current = burst;
  pointerXRef.current = pointerX;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const parent = canvas.parentElement;
    if (!parent) return;

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const particles = buildParticles();
    let raf = 0;
    let burstMix = 0;

    const render = (advance: boolean) => {
      const rect = parent.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.max(220, Math.round(rect.width));
      const h = Math.max(220, Math.round(rect.height));

      if (canvas.width !== w * dpr || canvas.height !== h * dpr) {
        canvas.width = w * dpr;
        canvas.height = h * dpr;
      }

      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);

      const targetBurst = burstRef.current ? 1 : 0;
      burstMix += (targetBurst - burstMix) * 0.12;

      const cx = w / 2;
      const cy = h / 2;
      const baseRadius = w * 0.35;
      const maxSpread = w * (0.14 + burstMix * 0.08);
      const speedMult = 1 + burstMix * 1.15;

      for (const p of particles) {
        if (advance) {
          p.progress = (p.progress + p.speed * speedMult) % 1;
        }

        const r = baseRadius + p.progress * maxSpread;
        const organicOffset =
          Math.sin(p.progress * Math.PI * p.wobbleFreq + p.phase) * p.wobbleAmp;
        const angle = p.angle + organicOffset + pointerXRef.current * 0.07;

        const rawX = cx + Math.cos(angle) * r;
        const rawY = cy + Math.sin(angle) * r;
        const px = Math.round(rawX / 2) * 2;
        const py = Math.round(rawY / 2) * 2;

        const alpha =
          p.progress < 0.15
            ? p.progress / 0.15
            : Math.max(0, 1 - (p.progress - 0.15) / 0.85);

        ctx.globalAlpha = alpha * (p.color === LIME ? 0.88 : 0.62);
        ctx.fillStyle = p.color;
        ctx.fillRect(px, py, p.size, p.size);
      }
      ctx.globalAlpha = 1;

      if (!reduceMotion && advance) {
        raf = requestAnimationFrame(() => render(true));
      }
    };

    if (reduceMotion) {
      render(false);
    } else {
      raf = requestAnimationFrame(() => render(true));
    }

    const ro =
      typeof ResizeObserver !== 'undefined'
        ? new ResizeObserver(() => render(false))
        : null;
    ro?.observe(parent);

    return () => {
      if (raf) cancelAnimationFrame(raf);
      ro?.disconnect();
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      className={`ring-dither-canvas ${className}`.trim()}
      aria-hidden="true"
    />
  );
}
