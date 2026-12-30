import { useEffect, useRef, useState } from 'react';

export interface OdometerProps {
  value: number | string;
  durationMs?: number;
  className?: string;
}

const NUM_RE = /\d+(?:\.\d+)?/g;

function extractNumbers(str: string): number[] {
  const matches = str.match(NUM_RE);
  return matches ? matches.map(Number) : [];
}

function interpolateString(template: string, fromNums: number[], toNums: number[], t: number): string {
  let idx = 0;
  return template.replace(NUM_RE, (match) => {
    const start = fromNums[idx] ?? toNums[idx] ?? 0;
    const end = toNums[idx] ?? 0;
    idx += 1;
    const decimals = match.includes('.') ? match.split('.')[1].length : 0;
    const current = start + (end - start) * t;
    return decimals > 0 ? current.toFixed(decimals) : String(Math.round(current));
  });
}

/**
 * Smoothly animates numeric values (integers, decimals, percentages, ratios)
 * from the previous value to the next without animating repeated renders.
 */
export function Odometer({ value, durationMs = 500, className = '' }: OdometerProps) {
  const targetStr = String(value);
  const [display, setDisplay] = useState(targetStr);
  const prevStrRef = useRef(targetStr);

  useEffect(() => {
    if (prevStrRef.current === targetStr) {
      setDisplay(targetStr);
      return;
    }

    const fromNums = extractNumbers(prevStrRef.current);
    const toNums = extractNumbers(targetStr);
    const reduceMotion =
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    if (reduceMotion || toNums.length === 0 || fromNums.length !== toNums.length) {
      prevStrRef.current = targetStr;
      setDisplay(targetStr);
      return;
    }

    let raf = 0;
    const startTime = performance.now();

    const tick = (now: number) => {
      const rawT = Math.min(1, (now - startTime) / durationMs);
      const eased = 1 - Math.pow(1 - rawT, 3);
      setDisplay(interpolateString(targetStr, fromNums, toNums, eased));

      if (rawT < 1) {
        raf = requestAnimationFrame(tick);
      } else {
        prevStrRef.current = targetStr;
        setDisplay(targetStr);
      }
    };

    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
      prevStrRef.current = targetStr;
    };
  }, [targetStr, durationMs]);

  return (
    <span className={`ds-odometer ${className}`.trim()} style={{ fontVariantNumeric: 'tabular-nums' }}>
      {display}
    </span>
  );
}
