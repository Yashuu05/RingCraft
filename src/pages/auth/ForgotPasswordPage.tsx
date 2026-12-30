import { useState } from 'react';
import type { FormEvent } from 'react';
import AuthLayout from '../../components/auth/AuthLayout';
import { useAuth } from '../../context/AuthContext';
import { Badge, Button, ErrorState, Input } from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface ForgotPasswordPageProps {
  onNavigate: (to: string) => void;
}

export default function ForgotPasswordPage({ onNavigate }: ForgotPasswordPageProps) {
  const { sendPasswordReset, status } = useAuth();
  const [email, setEmail] = useState('');
  const [fieldError, setFieldError] = useState<string | undefined>();
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);
  const [asyncState, setAsyncState] = useState<ButtonAsyncState>('idle');

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (asyncState === 'loading') return;
    setSubmitError(null);

    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setFieldError('Enter a valid email address.');
      return;
    }
    setFieldError(undefined);
    setAsyncState('loading');

    try {
      await sendPasswordReset(email);
      setAsyncState('success');
      setSent(true);
    } catch (err) {
      setAsyncState('error');
      setSubmitError(err instanceof Error ? err.message : 'Could not send reset email.');
    }
  };

  return (
    <AuthLayout
      title="Reset your password"
      subtitle="Enter your account email and Firebase Auth will send a password reset link."
      onNavigate={onNavigate}
    >
      {submitError && <ErrorState title="Reset request failed" message={submitError} />}

      {sent ? (
        <div className="auth-notice auth-notice--ok" role="status">
          <Badge tone="ok">Email sent</Badge>
          <p>
            If an account exists for <strong>{email}</strong>, a password reset link has been
            sent. Follow the link to set a new password.
          </p>
          <Button
            variant="primary"
            onClick={() => onNavigate('/login')}
          >
            Return to sign in
          </Button>
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          <Input
            label="Email address"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              if (asyncState !== 'idle') setAsyncState('idle');
            }}
            error={fieldError}
            placeholder="you@example.com"
            required
          />

          <Button
            type="submit"
            variant="primary"
            size="lg"
            asyncState={asyncState}
            loadingLabel="Sending reset link…"
            successLabel="Reset link sent"
            errorLabel="Try again"
            disabled={status === 'unconfigured'}
          >
            Send reset link
          </Button>
        </form>
      )}

      <p className="auth-footer-switch">
        Remembered your password?{' '}
        <a
          href="/login"
          className="auth-link"
          onClick={(e) => {
            e.preventDefault();
            onNavigate('/login');
          }}
        >
          Back to sign in
        </a>
      </p>
    </AuthLayout>
  );
}
