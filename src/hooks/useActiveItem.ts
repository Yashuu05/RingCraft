import { useEffect, useRef, useState } from 'react';

/**
 * Tracks which item in a vertical list sits at the middle of the screen.
 * Give each item `ref={register(i)}` and `data-index={i}`.
 */
export function useActiveItem(count: number) {
  const [active, setActive] = useState(0);
  const nodes = useRef<(HTMLElement | null)[]>([]);

  useEffect(() => {
    const items = nodes.current.slice(0, count).filter((n): n is HTMLElement => n !== null);
    if (!items.length) return;
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const index = Number((entry.target as HTMLElement).dataset.index);
          if (!Number.isNaN(index)) setActive(index);
        });
      },
      { rootMargin: '-45% 0px -45% 0px', threshold: 0 },
    );
    items.forEach((node) => io.observe(node));
    return () => io.disconnect();
  }, [count]);

  const register = (index: number) => (node: HTMLElement | null) => {
    nodes.current[index] = node;
  };

  return { active, register };
}
