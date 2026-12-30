import { useId, useState } from 'react';
import type { InputHTMLAttributes } from 'react';

export interface PasswordInputProps
  extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: string;
  hint?: string;
  error?: string;
  valid?: boolean;
}

export default function PasswordInput({
  label,
  hint,
  error,
  valid,
  id,
  className = '',
  ...rest
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false);
  const autoId = useId();
  const inputId = id ?? autoId;

  return (
    <div className="ds-field">
      <label className="ds-label" htmlFor={inputId}>
        {label}
      </label>
      <div className="ds-input-wrap auth-pw-wrap">
        <input
          id={inputId}
          type={visible ? 'text' : 'password'}
          className={`ds-input auth-pw-input${valid && !error ? ' is-valid' : ''} ${className}`.trim()}
          aria-invalid={Boolean(error) || undefined}
          {...rest}
        />
        <button
          type="button"
          className="auth-pw-toggle"
          aria-label={visible ? 'Hide password' : 'Show password'}
          aria-pressed={visible}
          onClick={() => setVisible((v) => !v)}
        >
          {visible ? 'Hide' : 'Show'}
        </button>
      </div>
      {hint && !error && <span className="ds-hint">{hint}</span>}
      {error && (
        <span className="ds-error-text" role="alert">
          {error}
        </span>
      )}
    </div>
  );
}
