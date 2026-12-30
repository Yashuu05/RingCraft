import type { CSSProperties, ReactNode } from 'react';

export interface ProgressBarProps {
  /** Measurable percentage (0–100). Omit for indeterminate mode; never fabricate progress. */
  value?: number;
  label: string;
  className?: string;
}

export function ProgressBar({ value, label, className = '' }: ProgressBarProps) {
  const determinate = typeof value === 'number';
  const clamped = determinate ? Math.max(0, Math.min(100, value)) : undefined;

  return (
    <div
      className={`ds-progress-track ${className}`.trim()}
      role="progressbar"
      aria-label={label}
      aria-valuemin={determinate ? 0 : undefined}
      aria-valuemax={determinate ? 100 : undefined}
      aria-valuenow={clamped}
    >
      <div
        className={`ds-progress-bar${determinate ? '' : ' ds-progress-bar--indeterminate'}`}
        style={determinate ? { width: `${clamped}%` } : undefined}
      />
    </div>
  );
}

export interface SkeletonProps {
  width?: string;
  height?: string;
  radius?: string;
  className?: string;
}

export function Skeleton({
  width = '100%',
  height = '1rem',
  radius,
  className = '',
}: SkeletonProps) {
  const style: CSSProperties = {
    width,
    height,
    ...(radius ? { borderRadius: radius } : {}),
  };
  return <span className={`ds-skeleton ${className}`.trim()} style={style} aria-hidden="true" />;
}

export function SkeletonRow() {
  return (
    <div
      style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '1rem', paddingBlock: '0.65rem' }}
      aria-hidden="true"
    >
      <Skeleton width="35%" height="0.95rem" />
      <Skeleton width="45%" height="0.9rem" />
      <Skeleton width="4.5rem" height="1.35rem" radius="6px" />
    </div>
  );
}

export function SkeletonCard() {
  return (
    <div className="ds-card ds-card-body" aria-hidden="true">
      <Skeleton width="40%" height="0.8rem" />
      <div style={{ marginTop: '0.75rem' }}>
        <Skeleton width="72%" height="1.35rem" />
      </div>
      <div style={{ marginTop: '1rem', display: 'grid', gap: '0.5rem' }}>
        <Skeleton width="100%" height="0.9rem" />
        <Skeleton width="86%" height="0.9rem" />
      </div>
    </div>
  );
}

export interface SkeletonHandoffProps {
  loading: boolean;
  skeleton: ReactNode;
  children: ReactNode;
  minHeight?: string;
}

/**
 * Preserves layout geometry while loading and cross-fades cleanly into actual content.
 */
export function SkeletonHandoff({
  loading,
  skeleton,
  children,
  minHeight,
}: SkeletonHandoffProps) {
  return (
    <div style={minHeight ? { minHeight } : undefined} aria-busy={loading || undefined}>
      {loading ? skeleton : <div className="ds-handoff-content">{children}</div>}
    </div>
  );
}
