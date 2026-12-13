import { useEffect, useRef } from 'react';
import { passProgress, stickyProgress } from '../lib/motion';

/**
 * Writes a `--p` CSS variable (0 to 1) on the element as the page scrolls.
 * CSS does the animating, React never re-renders.
 */
export function useScrollVar<T extends HTMLElement>(mode: 'pass' | 'sticky' = 'pass') {
  const ref = useRef<T>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let frame = 0;

    const write = () => {
      frame = 0;
      const { top, height } = el.getBoundingClientRect();
      const vh = window.innerHeight;
      const p = mode === 'pass' ? passProgress(top, height, vh) : stickyProgress(top, height, vh);
      el.style.setProperty('--p', p.toFixed(4));
    };
    const schedule = () => {
      if (!frame) frame = requestAnimationFrame(write);
    };

    write();
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    return () => {
      window.removeEventListener('scroll', schedule);
      window.removeEventListener('resize', schedule);
      if (frame) cancelAnimationFrame(frame);
    };
  }, [mode]);

  return ref;
}
