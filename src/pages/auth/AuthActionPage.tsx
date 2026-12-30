import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import AuthLayout from '../../components/auth/AuthLayout';
import PasswordInput from '../../components/auth/PasswordInput';
import { useAuth } from '../../context/AuthContext';
import { Badge, Button, ErrorState, SkeletonCard, SkeletonHandoff } from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface AuthActionPageProps {
  onNavigate: (to: string) => void;
}

export default function AuthActionPage({ onNavigate }: AuthActionPageProps) {
  const { verifyResetCode, confirmReset, verifyEmailCode } = useAuth();
  const params = new URLSearchParams(window.location.search);
  const mode = params.get('mode');
  const oobCode = params.get('oobCode') || '';

  const [checking, setChecking] = useState(true);
  const [verifiedEmail, setVerifiedEmail] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [pwError, setPwError] = useState<string | undefined>();
  const [asyncState, setAsyncState] = useState<ButtonAsyncState>('idle');

  useEffect(() => {
    let active = true;
    if (!oobCode || (mode !== 'resetPassword' && mode !== 'verifyEmail')) {
      setError('Invalid or missing action parameters.');
      setChecking(false);
      return;
    }

    if (mode === 'verifyEmail') {
      verifyEmailCode(oobCode)
        .then(() => {
          if (active) setDone(true);
        })
        .catch((err) => {
          if (active) setError(err instanceof Error ? err.message : 'Verification failed.');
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
          if (active) setError(err instanceof Error ? err.message : 'Invalid reset code.');
        })
        .finally(() => {
          if (active) setChecking(false);
        });
    }

    return () => {
      active = false;
    };
  }, [mode, oobCode, verifyEmailCode, verifyResetCode]);

  const handleResetSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (asyncState === 'loading') return;
    if (newPassword.length < 6) {
      setPwError('Password must be at least 6 characters.');
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwError('Passwords do not match.');
      return;
    }
    setPwError(undefined);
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

  const title = mode === 'verifyEmail' ? 'Email verification' : 'Choose a new password';
  const subtitle =
    mode === 'verifyEmail'
      ? 'Confirming your email address with Firebase Authentication.'
      : 'Complete your password reset below.';

  return (
    <AuthLayout title={title} subtitle={subtitle} onNavigate={onNavigate}>
      <SkeletonHandoff loading={checking} skeleton={<SkeletonCard />} minHeight="180px">
        {error ? (
          <ErrorState
            title="Action could not be completed"
            message={error}
            action={
              <Button variant="primary" onClick={() => onNavigate('/login')}>
                Back to sign in
              </Button>
            }
          />
        ) : done ? (
          <div className="auth-notice auth-notice--ok" role="status">
            <Badge tone="ok">{mode === 'verifyEmail' ? 'Email verified' : 'Password updated'}</Badge>
            <p>
              {mode === 'verifyEmail'
                ? 'Your email address is now verified.'
                : 'Your password has been updated. You can now sign in.'}
            </p>
            <Button variant="primary" onClick={() => onNavigate('/login')}>
              Continue to sign in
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
              onChange={(e) => setNewPassword(e.target.value)}
              error={pwError}
              required
            />
            <PasswordInput
              label="Confirm new password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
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
      </SkeletonHandoff>
    </AuthLayout>
  );
}
