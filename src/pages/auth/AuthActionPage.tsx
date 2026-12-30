import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import AuthLayout from '../../components/auth/AuthLayout';
import PasswordInput from '../../components/auth/PasswordInput';
import { useAuth } from '../../context/AuthContext';
import { Badge, Button, CheckmarkDraw, ErrorState, ProgressBar, Spinner } from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface AuthActionPageProps {
  onNavigate: (to: string) => void;
}

export default function AuthActionPage({ onNavigate }: AuthActionPageProps) {
  const {
    status,
    onboardingComplete,
    verifyResetCode,
    confirmReset,
    verifyEmailCode,
    resendVerificationEmail,
  } = useAuth();

  const params = new URLSearchParams(window.location.search);
  const mode = params.get('mode');
  const oobCode = params.get('oobCode') || '';

  const [checking, setChecking] = useState(true);
  const [verifiedEmail, setVerifiedEmail] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [touchedPw, setTouchedPw] = useState(false);
  const [asyncState, setAsyncState] = useState<ButtonAsyncState>('idle');
  const ranRef = useRef(false);

  useEffect(() => {
    if (ranRef.current) return;
    ranRef.current = true;
    let active = true;

    if (!oobCode || (mode !== 'resetPassword' && mode !== 'verifyEmail')) {
      setError('Invalid or missing verification/reset parameters in the link.');
      setChecking(false);
      return;
    }

    if (mode === 'verifyEmail') {
      verifyEmailCode(oobCode)
        .then(() => {
          if (active) setDone(true);
        })
        .catch((err) => {
          if (active) {
            setError(
              err instanceof Error
                ? err.message
                : 'Email verification failed. The link may have expired or already been used.',
            );
          }
        })
        .finally(() => {
          if (active) setChecking(false);
        });
    } else if (mode === 'resetPassword') {
      verifyResetCode(oobCode)
        .then((email) => {
          if (active) setVerifiedEmail(email);
        })
        .catch((err) => {
          if (active) {
            setError(
              err instanceof Error
                ? err.message
                : 'This password reset link is invalid or has expired.',
            );
          }
        })
        .finally(() => {
          if (active) setChecking(false);
        });
    }

    return () => {
      active = false;
    };
  }, [mode, oobCode, verifyEmailCode, verifyResetCode]);

  const pwValid = newPassword.length >= 6;
  const confirmValid = confirmPassword.length > 0 && newPassword === confirmPassword;
  const pwError =
    touchedPw && !pwValid
      ? 'Password must be at least 6 characters.'
      : touchedPw && confirmPassword.length > 0 && !confirmValid
        ? 'Passwords do not match.'
        : undefined;

  const handleResetSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (asyncState === 'loading') return;
    setTouchedPw(true);
    if (!pwValid || !confirmValid) return;

    setAsyncState('loading');
    try {
      await confirmReset(oobCode, newPassword);
      setAsyncState('success');
      setDone(true);
    } catch (err) {
      setAsyncState('error');
      setError(err instanceof Error ? err.message : 'Could not update password.');
    }
  };

  const nextRoute =
    status === 'authenticated'
      ? onboardingComplete
        ? '/workspace'
        : '/onboarding'
      : '/login';

  const title = mode === 'verifyEmail' ? 'Account Verification' : 'Reset Your Password';
  const subtitle =
    mode === 'verifyEmail'
      ? 'Confirming your email address with Firebase Authentication.'
      : 'Choose a new password for your RingCraft account.';

  return (
    <AuthLayout title={title} subtitle={subtitle} onNavigate={onNavigate}>
      {checking ? (
        <div
          className="auth-notice"
          role="status"
          aria-live="polite"
          style={{ background: 'var(--lavender-light)', paddingBlock: '1.5rem', justifyItems: 'center', textAlign: 'center' }}
        >
          <Spinner />
          <strong>
            {mode === 'verifyEmail' ? 'Verifying your account...' : 'Validating reset link...'}
          </strong>
          <p className="ds-text--muted">
            Validating your token securely with the authentication service.
          </p>
          <ProgressBar label="Verification in progress" />
        </div>
      ) : error ? (
        <ErrorState
          title="Verification could not be completed"
          message={error}
          action={
            <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
              {status === 'authenticated' && mode === 'verifyEmail' && (
                <Button
                  variant="subtle"
                  onClick={() => resendVerificationEmail().catch(() => {})}
                >
                  Resend verification email
                </Button>
              )}
              <Button variant="primary" onClick={() => onNavigate(nextRoute)}>
                {status === 'authenticated' ? 'Continue to workspace' : 'Back to sign in'}
              </Button>
            </div>
          }
        />
      ) : done ? (
        <div
          className="auth-notice auth-notice--ok"
          role="status"
          style={{ justifyItems: 'center', textAlign: 'center', paddingBlock: '1.5rem' }}
        >
          <CheckmarkDraw label="Confirmed" />
          <Badge tone="ok">{mode === 'verifyEmail' ? 'Verified' : 'Password updated'}</Badge>
          <strong>
            {mode === 'verifyEmail'
              ? 'Your account has been successfully verified.'
              : 'Your password has been updated.'}
          </strong>
          <Button variant="primary" onClick={() => onNavigate(nextRoute)}>
            {status === 'authenticated'
              ? onboardingComplete
                ? 'Open Workspace'
                : 'Continue to Onboarding'
              : 'Continue to Sign In'}
          </Button>
        </div>
      ) : (
        <form className="auth-form" onSubmit={handleResetSubmit} noValidate>
          {verifiedEmail && (
            <p className="ds-text--muted">
              Resetting password for <strong>{verifiedEmail}</strong>
            </p>
          )}
          <PasswordInput
            label="New password"
            autoComplete="new-password"
            value={newPassword}
            onChange={(e) => {
              setNewPassword(e.target.value);
              setTouchedPw(true);
            }}
            valid={touchedPw && pwValid}
            error={pwError}
            required
          />
          <PasswordInput
            label="Confirm new password"
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(e) => {
              setConfirmPassword(e.target.value);
              setTouchedPw(true);
            }}
            valid={touchedPw && confirmValid}
            required
          />
          <Button
            type="submit"
            variant="primary"
            size="lg"
            asyncState={asyncState}
            loadingLabel="Updating password…"
            successLabel="Password updated"
          >
            Update password
          </Button>
        </form>
      )}
    </AuthLayout>
  );
}
