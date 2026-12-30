import { useState } from 'react';
import type { FormEvent } from 'react';
import AuthLayout from '../../components/auth/AuthLayout';
import PasswordInput from '../../components/auth/PasswordInput';
import { useAuth } from '../../context/AuthContext';
import { Button, ErrorState, Input, useToast } from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface LoginPageProps {
  onNavigate: (to: string) => void;
}

export default function LoginPage({ onNavigate }: LoginPageProps) {
  const { login, sessionMessage, status } = useAuth();
  const { notify } = useToast();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [asyncState, setAsyncState] = useState<ButtonAsyncState>('idle');

  const validate = () => {
    const next: { email?: string; password?: string } = {};
    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      next.email = 'Enter a valid email address.';
    }
    if (!password) {
      next.password = 'Enter your password.';
    }
    setFieldErrors(next);
    return Object.keys(next).length === 0;
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (asyncState === 'loading') return;
    setSubmitError(null);
    if (!validate()) return;

    setAsyncState('loading');
    try {
      await login(email, password);
      setAsyncState('success');
      notify({ title: 'Signed in', description: 'Welcome back to RingCraft.', tone: 'ok' });
      onNavigate('/workspace');
    } catch (err) {
      setAsyncState('error');
      setSubmitError(err instanceof Error ? err.message : 'Sign-in failed.');
    }
  };

  return (
    <AuthLayout
      title="Sign in to RingCraft"
      subtitle="Access your synced workflows, preferences, and workspace."
      onNavigate={onNavigate}
    >
      {sessionMessage && (
        <div className="auth-notice auth-notice--warn" role="alert">
          {sessionMessage}
        </div>
      )}

      {submitError && (
        <ErrorState title="Sign-in failed" message={submitError} />
      )}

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
          error={fieldErrors.email}
          placeholder="you@example.com"
          required
        />

        <PasswordInput
          label="Password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => {
            setPassword(e.target.value);
            if (asyncState !== 'idle') setAsyncState('idle');
          }}
          error={fieldErrors.password}
          placeholder="Enter your password"
          required
        />

        <div className="auth-row-between">
          <a
            href="/forgot-password"
            className="auth-link"
            onClick={(e) => {
              e.preventDefault();
              onNavigate('/forgot-password');
            }}
          >
            Forgot password?
          </a>
        </div>

        <Button
          type="submit"
          variant="primary"
          size="lg"
          asyncState={asyncState}
          loadingLabel="Signing in…"
          successLabel="Signed in"
          errorLabel="Try again"
          disabled={status === 'unconfigured'}
        >
          Sign in
        </Button>
      </form>

      <p className="auth-footer-switch">
        New to RingCraft?{' '}
        <a
          href="/signup"
          className="auth-link"
          onClick={(e) => {
            e.preventDefault();
            onNavigate('/signup');
          }}
        >
          Create an account
        </a>
      </p>
    </AuthLayout>
  );
}
