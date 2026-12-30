import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { CheckCircleIcon, CloseIcon } from '../components/Icons';

export type ButtonVariant = 'primary' | 'ghost' | 'subtle' | 'danger' | 'light' | 'outline-light';
export type ButtonSize = 'sm' | 'md' | 'lg';
export type ButtonAsyncState = 'idle' | 'loading' | 'success' | 'error';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  asyncState?: ButtonAsyncState;
  /** Optional measurable progress (0–100). Never fabricate percentages. */
  progress?: number;
  loadingLabel?: string;
  successLabel?: string;
  errorLabel?: string;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

export function Spinner({ className = '' }: { className?: string }) {
  return (
    <svg
      className={`ds-spinner ${className}`.trim()}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.4"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="9" strokeOpacity="0.25" />
      <path d="M21 12a9 9 0 0 0-9-9" strokeLinecap="round" />
    </svg>
  );
}

export function Button({
  variant = 'primary',
  size = 'md',
  asyncState = 'idle',
  progress,
  loadingLabel = 'Working…',
  successLabel = 'Done',
  errorLabel = 'Failed',
  leftIcon,
  rightIcon,
  disabled,
  className = '',
  children,
  type = 'button',
  ...rest
}: ButtonProps) {
  const isLoading = asyncState === 'loading';
  const clampedProgress =
    typeof progress === 'number' ? Math.max(0, Math.min(100, progress)) : undefined;

  let content: ReactNode = (
    <>
      {leftIcon}
      <span>{children}</span>
      {rightIcon}
    </>
  );

  if (asyncState === 'loading') {
    content = (
      <>
        <Spinner />
        <span>
          {loadingLabel}
          {clampedProgress !== undefined ? ` (${Math.round(clampedProgress)}%)` : ''}
        </span>
      </>
    );
  } else if (asyncState === 'success') {
    content = (
      <>
        <CheckCircleIcon />
        <span>{successLabel}</span>
      </>
    );
  } else if (asyncState === 'error') {
    content = (
      <>
        <CloseIcon />
        <span>{errorLabel}</span>
      </>
    );
  }

  return (
    <button
      type={type}
      disabled={disabled || isLoading}
      data-state={asyncState}
      aria-busy={isLoading || undefined}
      className={`ds-btn ds-btn--${variant} ds-btn--${size} ${className}`.trim()}
      {...rest}
    >
      {isLoading && clampedProgress !== undefined && (
        <span
          className="ds-btn-progress"
          style={{ width: `${clampedProgress}%` }}
          aria-hidden="true"
        />
      )}
      <span className="ds-btn-content" aria-live="polite">
        {content}
      </span>
    </button>
  );
}
