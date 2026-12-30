import { useState } from 'react';
import type { FormEvent } from 'react';
import AuthLayout from '../../components/auth/AuthLayout';
import PasswordInput from '../../components/auth/PasswordInput';
import { useAuth } from '../../context/AuthContext';
import { Button, ErrorState, Input, useToast } from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface SignupPageProps {
  onNavigate: (to: string) => void;
}

export default function SignupPage({ onNavigate }: SignupPageProps) {
  const { signup, status } = useAuth();
  const { notify } = useToast();

  const [displayName, setDisplayName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [fieldErrors, setFieldErrors] = useState<{
    displayName?: string;
    email?: string;
    password?: string;
    confirmPassword?: string;
  }>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [asyncState, setAsyncState] = useState<ButtonAsyncState>('idle');

  const validate = () => {
    const next: typeof fieldErrors = {};
    if (displayName.trim().length < 2) {
      next.displayName = 'Enter a display name (at least 2 characters).';
    }
    if (!email.trim() || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      next.email = 'Enter a valid email address.';
    }
    if (password.length < 6) {
      next.password = 'Password must be at least 6 characters.';
    }
    if (confirmPassword !== password) {
      next.confirmPassword = 'Passwords do not match.';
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
      await signup(displayName, email, password);
      setAsyncState('success');
      notify({
        title: 'Account created',
        description: 'Verification email sent. Complete your preferences next.',
        tone: 'ok',
      });
      onNavigate('/onboarding');
    } catch (err) {
      setAsyncState('error');
      setSubmitError(err instanceof Error ? err.message : 'Registration failed.');
    }
  };

  return (
    <AuthLayout
      title="Create your RingCraft account"
      subtitle="Register once to sync portable workflows and personalize your execution defaults."
      onNavigate={onNavigate}
    >
      {submitError && <ErrorState title="Registration failed" message={submitError} />}

      <form className="auth-form" onSubmit={handleSubmit} noValidate>
        <Input
          label="Display name"
          type="text"
          autoComplete="name"
          value={displayName}
          onChange={(e) => {
            setDisplayName(e.target.value);
            if (asyncState !== 'idle') setAsyncState('idle');
          }}
          error={fieldErrors.displayName}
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
            if (asyncState !== 'idle') setAsyncState('idle');
          }}
          error={fieldErrors.email}
          placeholder="you@example.com"
          required
        />

        <PasswordInput
          label="Password"
          autoComplete="new-password"
          value={password}
          onChange={(e) => {
            setPassword(e.target.value);
            if (asyncState !== 'idle') setAsyncState('idle');
          }}
          hint="Minimum 6 characters."
          error={fieldErrors.password}
          placeholder="Create a password"
          required
        />

        <PasswordInput
          label="Confirm password"
          autoComplete="new-password"
          value={confirmPassword}
          onChange={(e) => {
            setConfirmPassword(e.target.value);
            if (asyncState !== 'idle') setAsyncState('idle');
          }}
          error={fieldErrors.confirmPassword}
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
      </form>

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
