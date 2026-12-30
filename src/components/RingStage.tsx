import { useEffect, useRef, useState } from 'react';
import type { CSSProperties } from 'react';
import { RING_COUNT, clamp, lerp, ringTransform, worldTransform } from '../lib/motion';
import RingParticleBurst from './RingParticleBurst';

type Pose = { scroll: number; x: number; y: number };

/**
 * Four interlocking 3D rings paired with the isolated RingParticleBurst canvas.
 * Scrolling twists the rings; pointer movement tilts the cluster; hover intensifies particle dispersion.
 */
export default function RingStage() {
  const worldRef = useRef<HTMLDivElement>(null);
  const ringRefs = useRef<(HTMLDivElement | null)[]>([]);
  const [hovered, setHovered] = useState(false);
  const [pointerX, setPointerX] = useState(0);
  const [localCursor, setLocalCursor] = useState<{ x: number; y: number } | null>(null);

  useEffect(() => {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const target: Pose = { scroll: 0, x: 0, y: 0 };
    const current: Pose = { scroll: 0, x: 0, y: 0 };
    let frame = 0;

    const apply = () => {
      if (worldRef.current) {
        worldRef.current.style.transform = worldTransform(current.scroll, current.x, current.y);
      }
      ringRefs.current.forEach((node, i) => {
        if (node) node.style.transform = ringTransform(i, current.scroll);
      });
    };

    const step = () => {
      current.scroll = lerp(current.scroll, target.scroll, 0.08);
      current.x = lerp(current.x, target.x, 0.08);
      current.y = lerp(current.y, target.y, 0.08);
      apply();
      const settled =
        Math.abs(current.scroll - target.scroll) < 0.0005 &&
        Math.abs(current.x - target.x) < 0.0005 &&
        Math.abs(current.y - target.y) < 0.0005;
      frame = settled ? 0 : requestAnimationFrame(step);
    };

    const kick = () => {
      if (reduceMotion) {
        Object.assign(current, target);
        apply();
        return;
      }
      if (!frame) frame = requestAnimationFrame(step);
    };

    const onScroll = () => {
      target.scroll = clamp(window.scrollY / (window.innerHeight * 1.1));
      kick();
    };
    const onPointer = (event: PointerEvent) => {
      const nx = (event.clientX / window.innerWidth - 0.5) * 2;
      target.x = nx;
      target.y = (event.clientY / window.innerHeight - 0.5) * 2;
      setPointerX(nx);
      kick();
    };

    onScroll();
    apply();
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('pointermove', onPointer, { passive: true });

    return () => {
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('pointermove', onPointer);
      if (frame) cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <div
      className={`ring-stage${hovered ? ' is-hovered' : ''}`}
      aria-hidden="true"
      onMouseEnter={(e) => {
        setHovered(true);
        const rect = e.currentTarget.getBoundingClientRect();
        setLocalCursor({
          x: (e.clientX - rect.left) / Math.max(1, rect.width),
          y: (e.clientY - rect.top) / Math.max(1, rect.height),
        });
      }}
      onMouseMove={(e) => {
        const rect = e.currentTarget.getBoundingClientRect();
        setLocalCursor({
          x: (e.clientX - rect.left) / Math.max(1, rect.width),
          y: (e.clientY - rect.top) / Math.max(1, rect.height),
        });
      }}
      onMouseLeave={() => {
        setHovered(false);
        setLocalCursor(null);
      }}
    >
      <RingParticleBurst burst={hovered} pointerX={pointerX} cursor={localCursor} />
      <div className="ring-world" ref={worldRef}>
        {Array.from({ length: RING_COUNT }, (_, i) => (
          <div className="ring-assembly" style={{ '--i': i } as CSSProperties} key={i}>
            <div
              className={`ring ring-${i}`}
              ref={(node) => {
                ringRefs.current[i] = node;
              }}
            />
          </div>
        ))}
        <div className="ring-core" />
      </div>
      <div className="ring-shadow" />
    </div>
  );
}
