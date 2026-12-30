import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { GoogleIcon } from '../../components/Icons';
import AuthLayout from '../../components/auth/AuthLayout';
import PasswordInput from '../../components/auth/PasswordInput';
import { useAuth } from '../../context/AuthContext';
import { Button, CheckmarkDraw, ErrorState, Input, useToast } from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface SignupPageProps {
  onNavigate: (to: string, replace?: boolean) => void;
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export default function SignupPage({ onNavigate }: SignupPageProps) {
  const { signup, loginWithGoogle, status, onboardingComplete } = useAuth();
  const { notify } = useToast();

  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [touched, setTouched] = useState({
    displayName: false,
    email: false,
    password: false,
    confirmPassword: false,
  });
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [asyncState, setAsyncState] = useState<ButtonAsyncState>('idle');
  const [confirmed, setConfirmed] = useState(false);

  useEffect(() => {
    if (status === 'authenticated' && !confirmed && asyncState === 'idle') {
      onNavigate(onboardingComplete ? '/workspace' : '/onboarding', true);
    }
  }, [status, onboardingComplete, confirmed, asyncState, onNavigate]);

  const nameValid = displayName.trim().length >= 2;
  const emailValid = EMAIL_RE.test(email.trim());
  const passwordValid = password.length >= 6;
  const confirmValid = confirmPassword.length > 0 && confirmPassword === password;

  const nameError =
    touched.displayName && !nameValid ? 'Enter at least 2 characters.' : undefined;
  const emailError =
    touched.email && !emailValid ? 'Enter a valid email address.' : undefined;
  const passwordError =
    touched.password && !passwordValid ? 'Password must be at least 6 characters.' : undefined;
  const confirmError =
    touched.confirmPassword && !confirmValid ? 'Passwords do not match.' : undefined;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (asyncState === 'loading') return;
    setTouched({ displayName: true, email: true, password: true, confirmPassword: true });
    setSubmitError(null);
    if (!nameValid || !emailValid || !passwordValid || !confirmValid) return;

    setAsyncState('loading');
    try {
      const result = await signup(displayName, email, password);
      setAsyncState('success');
      setConfirmed(true);
      notify({
        title: 'Account created',
        description: 'Verification email sent. Complete your preferences next.',
        tone: 'ok',
      });
      window.setTimeout(() => {
        onNavigate(result.needsOnboarding ? '/onboarding' : '/workspace', true);
      }, 450);
    } catch (err) {
      setAsyncState('error');
      setSubmitError(err instanceof Error ? err.message : 'Registration failed.');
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
      }, 450);
    } catch (err) {
      setAsyncState('error');
      setSubmitError(err instanceof Error ? err.message : 'Google sign-in failed.');
    }
  };

  return (
    <AuthLayout
      title="Create your RingCraft account"
      subtitle="Register once to sync portable workflows and personalize your execution defaults."
      onNavigate={onNavigate}
    >
      {submitError && <ErrorState title="Registration failed" message={submitError} />}

      {confirmed ? (
        <div className="auth-notice auth-notice--ok" role="status" style={{ justifyItems: 'center', textAlign: 'center', paddingBlock: '1.5rem' }}>
          <CheckmarkDraw label="Account created" />
          <strong>Account ready</strong>
          <p className="ds-text--muted">Opening onboarding…</p>
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleSubmit} noValidate>
          <Input
            label="Display name"
            type="text"
            autoComplete="name"
            value={displayName}
            onChange={(e) => {
              setDisplayName(e.target.value);
              if (!touched.displayName && e.target.value.length > 0) {
                setTouched((t) => ({ ...t, displayName: true }));
              }
              if (asyncState !== 'idle') setAsyncState('idle');
            }}
            onBlur={() => setTouched((t) => ({ ...t, displayName: true }))}
            error={nameError}
            valid={touched.displayName && nameValid}
            placeholder="e.g., Alex"
            required
          />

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
            autoComplete="new-password"
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              if (!touched.password && e.target.value.length > 0) {
                setTouched((t) => ({ ...t, password: true }));
              }
              if (asyncState !== 'idle') setAsyncState('idle');
            }}
            onBlur={() => setTouched((t) => ({ ...t, password: true }))}
            hint={passwordValid ? 'Password meets length requirement.' : 'Minimum 6 characters.'}
            error={passwordError}
            valid={touched.password && passwordValid}
            placeholder="Create a password"
            required
          />

          <PasswordInput
            label="Confirm password"
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(e) => {
              setConfirmPassword(e.target.value);
              if (!touched.confirmPassword && e.target.value.length > 0) {
                setTouched((t) => ({ ...t, confirmPassword: true }));
              }
              if (asyncState !== 'idle') setAsyncState('idle');
            }}
            onBlur={() => setTouched((t) => ({ ...t, confirmPassword: true }))}
            error={confirmError}
            valid={touched.confirmPassword && confirmValid}
            placeholder="Re-enter your password"
            required
          />

          <Button
            type="submit"
            variant="primary"
            size="lg"
            asyncState={asyncState}
            loadingLabel="Creating account…"
            successLabel="Account created"
            errorLabel="Try again"
            disabled={status === 'unconfigured'}
          >
            Create account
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
        Already have an account?{' '}
        <a
          href="/login"
          className="auth-link"
          onClick={(e) => {
            e.preventDefault();
            onNavigate('/login');
          }}
        >
          Sign in
        </a>
      </p>
    </AuthLayout>
  );
}
