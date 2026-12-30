import { useId } from 'react';
import type {
  InputHTMLAttributes,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from 'react';

interface FieldShellProps {
  label?: string;
  hint?: string;
  error?: string;
  valid?: boolean;
  htmlFor?: string;
}

export interface InputProps
  extends InputHTMLAttributes<HTMLInputElement>,
    FieldShellProps {}

export function Input({
  label,
  hint,
  error,
  valid,
  id,
  className = '',
  ...rest
}: InputProps) {
  const autoId = useId();
  const inputId = id ?? autoId;
  const hintId = hint ? `${inputId}-hint` : undefined;
  const errId = error ? `${inputId}-err` : undefined;

  return (
    <div className="ds-field">
      {label && (
        <label className="ds-label" htmlFor={inputId}>
          {label}
        </label>
      )}
      <div className="ds-input-wrap">
        <input
          id={inputId}
          className={`ds-input${valid && !error ? ' is-valid' : ''} ${className}`.trim()}
          aria-invalid={Boolean(error) || undefined}
          aria-describedby={[hintId, errId].filter(Boolean).join(' ') || undefined}
          {...rest}
        />
      </div>
      {hint && !error && (
        <span id={hintId} className="ds-hint">
          {hint}
        </span>
      )}
      {error && (
        <span id={errId} className="ds-error-text" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

export interface TextareaProps
  extends TextareaHTMLAttributes<HTMLTextAreaElement>,
    FieldShellProps {}

export function Textarea({
  label,
  hint,
  error,
  id,
  className = '',
  ...rest
}: TextareaProps) {
  const autoId = useId();
  const inputId = id ?? autoId;

  return (
    <div className="ds-field">
      {label && (
        <label className="ds-label" htmlFor={inputId}>
          {label}
        </label>
      )}
      <textarea
        id={inputId}
        className={`ds-textarea ${className}`.trim()}
        aria-invalid={Boolean(error) || undefined}
        {...rest}
      />
      {hint && !error && <span className="ds-hint">{hint}</span>}
      {error && (
        <span className="ds-error-text" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

export interface SelectProps
  extends SelectHTMLAttributes<HTMLSelectElement>,
    FieldShellProps {}

export function Select({
  label,
  hint,
  error,
  id,
  className = '',
  children,
  ...rest
}: SelectProps) {
  const autoId = useId();
  const inputId = id ?? autoId;

  return (
    <div className="ds-field">
      {label && (
        <label className="ds-label" htmlFor={inputId}>
          {label}
        </label>
      )}
      <select
        id={inputId}
        className={`ds-select ${className}`.trim()}
        aria-invalid={Boolean(error) || undefined}
        {...rest}
      >
        {children}
      </select>
      {hint && !error && <span className="ds-hint">{hint}</span>}
      {error && (
        <span className="ds-error-text" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}

export interface CheckboxProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
}

export function Checkbox({ label, className = '', ...rest }: CheckboxProps) {
  return (
    <label className={`ds-checkbox ${className}`.trim()}>
      <input type="checkbox" {...rest} />
      <span>{label}</span>
    </label>
  );
}

export interface ToggleProps {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  disabled?: boolean;
  id?: string;
}

export function Toggle({
  checked,
  onChange,
  label,
  disabled = false,
  id,
}: ToggleProps) {
  const autoId = useId();
  const controlId = id ?? autoId;

  return (
    <div className="ds-toggle">
      <button
        id={controlId}
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        className="ds-toggle-btn"
        onClick={() => onChange(!checked)}
      >
        <span className="ds-toggle-thumb" aria-hidden="true" />
      </button>
      <label htmlFor={controlId} className="ds-label">
        {label}
      </label>
    </div>
  );
}
