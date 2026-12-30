import { useEffect, useRef } from 'react';

interface RingShard {
  /** Base angle around the ring (0..2π). */
  angle: number;
  /** Which of the 4 interlocking rings (0..3) or core (-1) this shard belongs to. */
  ringIdx: number;
  /** Elliptical tilt & rotation approximating the 3D ring orientation. */
  tiltX: number;
  tiltY: number;
  rot: number;
  /** Radial & tangential explosion velocity factors when disintegrating. */
  vx: number;
  vy: number;
  spin: number;
  /** Base pixel size (2..5.5). */
  size: number;
  isLime: boolean;
  shadeIdx: number;
  /** Staggered break-away threshold (0..0.55) so the ring fractures organically. */
  delay: number;
  /** Ambient drift phase. */
  phase: number;
  ambientSpeed: number;
}

export interface RingParticleBurstProps {
  /** Triggers ring disintegration & radial particle dispersion on hover. */
  burst?: boolean;
  /** Normalized horizontal pointer offset (-1 to 1). */
  pointerX?: number;
  /** Normalized local cursor coordinates (0..1) inside the stage while hovered. */
  cursor?: { x: number; y: number } | null;
  className?: string;
}

const SHARD_COUNT = 340;
const LIME = '#C8FF00';
const DARK_MODE_NEUTRALS = ['#F5F3EF', '#B8B6B0', '#6E7270'];
const LIGHT_MODE_NEUTRALS = ['#050606', '#2B2E2D', '#5E6260'];

// Approximate 2D elliptical projections matching the 4 interlocking 3D rings
const RING_PROJECTIONS = [
  { tiltX: 0.96, tiltY: 0.88, rot: -0.22 },
  { tiltX: 0.56, tiltY: 0.98, rot: 0.28 },
  { tiltX: 0.82, tiltY: 0.62, rot: 0.72 },
  { tiltX: 0.64, tiltY: 0.92, rot: -0.68 },
];

function buildShards(): RingShard[] {
  return Array.from({ length: SHARD_COUNT }, (_, i) => {
    const isCore = i >= SHARD_COUNT - 28;
    const ringIdx = isCore ? -1 : i % 4;
    const proj = isCore
      ? { tiltX: 0.14, tiltY: 0.14, rot: 0 }
      : RING_PROJECTIONS[ringIdx];
    const angle = (i * 2.3999632) % (Math.PI * 2);
    const isLime = isCore ? i % 2 === 0 : i % 3 === 0;
    const outAngle = angle + ((i % 7) - 3) * 0.14;
    const speedMag = 0.55 + ((i * 17) % 10) * 0.11;

    return {
      angle,
      ringIdx,
      tiltX: proj.tiltX,
      tiltY: proj.tiltY,
      rot: proj.rot,
      vx: Math.cos(outAngle) * speedMag,
      vy: Math.sin(outAngle) * speedMag,
      spin: ((i % 5) - 2) * 0.45,
      size: isLime ? (i % 2 === 0 ? 4.5 : 3.5) : i % 4 === 0 ? 4 : 2.5,
      isLime,
      shadeIdx: i % 3,
      delay: (i % 13) * 0.032,
      phase: i * 0.618,
      ambientSpeed: 0.002 + (i % 6) * 0.00045,
    };
  });
}

function isDarkThemeActive(): boolean {
  if (typeof document === 'undefined') return false;
  const attr = document.documentElement.getAttribute('data-theme');
  if (attr === 'dark') return true;
  if (attr === 'light') return false;
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ?? false;
}

/**
 * Ring-body disintegration & radial particle dispersion canvas.
 * On hover, shards sampled directly along the 4 interlocking rings and core break apart
 * and disperse outward as the solid rings dissolve, then reassemble on mouse leave.
 */
export default function RingParticleBurst({
  burst = false,
  pointerX = 0,
  cursor = null,
  className = '',
}: RingParticleBurstProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const burstRef = useRef(burst);
  const pointerXRef = useRef(pointerX);
  const cursorRef = useRef(cursor);

  burstRef.current = burst;
  pointerXRef.current = pointerX;
  cursorRef.current = cursor;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const parent = canvas.parentElement;
    if (!parent) return;

    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const shards = buildShards();
    let raf = 0;
    let disintegrateMix = 0;
    let time = 0;
    let smoothCursorX = 0.5;
    let smoothCursorY = 0.5;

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

      if (advance) {
        time += 1;
        const target = burstRef.current ? 1 : 0;
        const easeRate = burstRef.current ? 0.085 : 0.11;
        disintegrateMix += (target - disintegrateMix) * easeRate;

        const targetCx = cursorRef.current ? cursorRef.current.x : 0.5;
        const targetCy = cursorRef.current ? cursorRef.current.y : 0.5;
        smoothCursorX += (targetCx - smoothCursorX) * 0.14;
        smoothCursorY += (targetCy - smoothCursorY) * 0.14;
      }

      const neutrals = isDarkThemeActive() ? DARK_MODE_NEUTRALS : LIGHT_MODE_NEUTRALS;
      const cx = w / 2;
      const cy = h / 2;
      const cursorPx = smoothCursorX * w;
      const cursorPy = smoothCursorY * h;
      const ringRadius = w * 0.36;
      const maxDisperse = w * 0.24;

      for (let idx = 0; idx < shards.length; idx++) {
        const s = shards[idx];

        // Ambient subtle outer-edge shimmer even when idle
        const ambientPulse = ((time * s.ambientSpeed + s.phase) % 1);
        const isAmbientRing = idx % 5 === 0;

        // Local disintegration progress per shard (staggered fracture)
        const localT = Math.max(
          0,
          Math.min(1, (disintegrateMix - s.delay * 0.55) / (1 - s.delay * 0.55)),
        );

        if (localT <= 0.01 && !isAmbientRing) {
          continue;
        }

        // Point on the tilted ring circumference
        const a = s.angle + pointerXRef.current * 0.06 + (s.ringIdx >= 0 ? time * 0.0012 : 0);
        const ex = Math.cos(a) * ringRadius * s.tiltX;
        const ey = Math.sin(a) * ringRadius * s.tiltY;
        const cosR = Math.cos(s.rot);
        const sinR = Math.sin(s.rot);
        const baseX = cx + ex * cosR - ey * sinR;
        const baseY = cy + ex * sinR + ey * cosR;

        // Disintegration displacement: break off the ring & scatter outward
        const eased = 1 - Math.pow(1 - localT, 2.2);
        const swirl = eased * s.spin * 0.65;
        const dispX =
          (s.vx * Math.cos(swirl) - s.vy * Math.sin(swirl)) * eased * maxDisperse +
          (isAmbientRing && localT < 0.15 ? Math.cos(a) * ambientPulse * (w * 0.055) : 0);
        const dispY =
          (s.vx * Math.sin(swirl) + s.vy * Math.cos(swirl)) * eased * maxDisperse +
          (isAmbientRing && localT < 0.15 ? Math.sin(a) * ambientPulse * (w * 0.055) : 0);

        let rawX = baseX + dispX;
        let rawY = baseY + dispY;

        // Cursor-follow attraction while hovered: shards drift toward & swirl around the cursor
        if (disintegrateMix > 0.02 && cursorRef.current) {
          const dx = cursorPx - rawX;
          const dy = cursorPy - rawY;
          const dist = Math.hypot(dx, dy);
          const influence = Math.max(0, 1 - dist / (w * 0.62));
          const pull = (0.16 + influence * 0.42) * eased;
          rawX += dx * pull;
          rawY += dy * pull;
        }

        const px = Math.round(rawX / 2) * 2;
        const py = Math.round(rawY / 2) * 2;

        // Alpha: shards appear brightly as the solid ring dissolves, then gently fade at outer edge
        const burstAlpha =
          localT < 0.2
            ? localT / 0.2
            : Math.max(0.12, 1 - Math.pow((localT - 0.2) / 0.8, 1.8) * 0.65);
        const ambientAlpha =
          isAmbientRing && localT < 0.15
            ? (ambientPulse < 0.2 ? ambientPulse / 0.2 : 1 - (ambientPulse - 0.2) / 0.8) * 0.55
            : 0;
        const finalAlpha = Math.max(burstAlpha * Math.min(1, disintegrateMix * 2.2), ambientAlpha);

        if (finalAlpha <= 0.02) continue;

        const size = s.size * (1 + eased * 0.3);
        ctx.globalAlpha = finalAlpha * (s.isLime ? 0.95 : 0.82);
        ctx.fillStyle = s.isLime ? LIME : neutrals[s.shadeIdx];
        ctx.fillRect(px - size / 2, py - size / 2, size, size);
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
