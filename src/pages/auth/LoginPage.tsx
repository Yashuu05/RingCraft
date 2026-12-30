import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { GoogleIcon } from '../../components/Icons';
import AuthLayout from '../../components/auth/AuthLayout';
import PasswordInput from '../../components/auth/PasswordInput';
import { useAuth } from '../../context/AuthContext';
import { Button, CheckmarkDraw, ErrorState, Input, useToast } from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface LoginPageProps {
  onNavigate: (to: string, replace?: boolean) => void;
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function LoginPage({ onNavigate }: LoginPageProps) {
  const { login, loginWithGoogle, sessionMessage, status, onboardingComplete } = useAuth();
  const { notify } = useToast();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [touched, setTouched] = useState<{ email: boolean; password: boolean }>({
    email: false,
    password: false,
  });
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [asyncState, setAsyncState] = useState<ButtonAsyncState>('idle');
  const [confirmed, setConfirmed] = useState(false);

  // Redirect if user lands on /login while already authenticated
  useEffect(() => {
    if (status === 'authenticated' && !confirmed && asyncState === 'idle') {
      onNavigate(onboardingComplete ? '/workspace' : '/onboarding', true);
    }
  }, [status, onboardingComplete, confirmed, asyncState, onNavigate]);

  const emailValid = EMAIL_RE.test(email.trim());
  const passwordValid = password.length >= 1;

  const emailError = touched.email && !emailValid ? 'Enter a valid email address.' : undefined;
  const passwordError = touched.password && !passwordValid ? 'Enter your password.' : undefined;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (asyncState === 'loading') return;
    setTouched({ email: true, password: true });
    setSubmitError(null);
    if (!emailValid || !passwordValid) return;

    setAsyncState('loading');
    try {
      const result = await login(email, password);
      setAsyncState('success');
      setConfirmed(true);
      notify({ title: 'Signed in', description: 'Welcome back to RingCraft.', tone: 'ok' });
      window.setTimeout(() => {
        onNavigate(result.needsOnboarding ? '/onboarding' : '/workspace', true);
      }, 420);
    } catch (err) {
      setAsyncState('error');
      setSubmitError(err instanceof Error ? err.message : 'Sign-in failed.');
    }
  };

  const handleGoogle = async () => {
    if (asyncState === 'loading') return;
    setSubmitError(null);
    setAsyncState('loading');
    try {
      const result = await loginWithGoogle();
      setAsyncState('success');
      setConfirmed(true);
      notify({ title: 'Signed in with Google', tone: 'ok' });
      window.setTimeout(() => {
        onNavigate(result.needsOnboarding ? '/onboarding' : '/workspace', true);
      }, 420);
    } catch (err) {
      setAsyncState('error');
      setSubmitError(err instanceof Error ? err.message : 'Google sign-in failed.');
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

      {submitError && <ErrorState title="Sign-in failed" message={submitError} />}

      {confirmed ? (
        <div className="auth-notice auth-notice--ok" role="status" style={{ justifyItems: 'center', textAlign: 'center', paddingBlock: '1.5rem' }}>
          <CheckmarkDraw label="Sign-in confirmed" />
          <strong>Signed in successfully</strong>
          <p className="ds-text--muted">Opening your RingCraft workspace…</p>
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
              if (!touched.email && e.target.value.length > 0) {
                setTouched((t) => ({ ...t, email: true }));
              }
              if (asyncState !== 'idle') setAsyncState('idle');
            }}
            onBlur={() => setTouched((t) => ({ ...t, email: true }))}
            error={emailError}
            valid={touched.email && emailValid}
            placeholder="you@example.com"
            required
          />

          <PasswordInput
            label="Password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (!touched.password && e.target.value.length > 0) {
                setTouched((t) => ({ ...t, password: true }));
              }
              if (asyncState !== 'idle') setAsyncState('idle');
            }}
            onBlur={() => setTouched((t) => ({ ...t, password: true }))}
            error={passwordError}
            valid={touched.password && passwordValid}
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

          <Button
            type="button"
            variant="ghost"
            size="lg"
            leftIcon={<GoogleIcon />}
            disabled={status === 'unconfigured' || asyncState === 'loading'}
            onClick={handleGoogle}
          >
            Continue with Google
          </Button>
        </form>
      )}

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
