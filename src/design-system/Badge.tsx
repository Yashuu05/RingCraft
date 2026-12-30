import type { HTMLAttributes, ReactNode } from 'react';

export type BadgeTone = 'neutral' | 'cobalt' | 'info' | 'ok' | 'ask' | 'stop';

export interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
  dot?: boolean;
  pulse?: boolean;
  children: ReactNode;
}

export function Badge({
  tone = 'neutral',
  dot = false,
  pulse = false,
  className = '',
  children,
  ...rest
}: BadgeProps) {
  return (
    <span className={`ds-badge ds-badge--${tone} ${className}`.trim()} {...rest}>
      {dot && (
        <span
          className={`ds-status-dot${pulse ? ' ds-status-dot--pulse' : ''}`}
          aria-hidden="true"
        />
      )}
      {children}
    </span>
  );
}
