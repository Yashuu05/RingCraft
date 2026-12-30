import { useState } from 'react';
import type { FormEvent } from 'react';
import AuthLayout from '../../components/auth/AuthLayout';
import { useAuth } from '../../context/AuthContext';
import {
  Badge,
  Button,
  ErrorState,
  Input,
  Select,
  useToast,
} from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface OnboardingPageProps {
  onNavigate: (to: string) => void;
}

export default function OnboardingPage({ onNavigate }: OnboardingPageProps) {
  const {
    firebaseUser,
    profile,
    capabilities,
    localApiToken,
    setLocalApiToken,
    savePreferences,
    resendVerificationEmail,
    refreshVerificationStatus,
    markOnboardingComplete,
  } = useAuth();
  const { notify } = useToast();

  const [language, setLanguage] = useState<'en' | 'hi'>(
    profile?.preferences.preferred_language ?? 'en',
  );
  const [naming, setNaming] = useState(
    profile?.preferences.output_naming_preference ?? 'snake_case',
  );
  const [tokenInput, setTokenInput] = useState(localApiToken);
  const [error, setError] = useState<string | null>(null);
  const [asyncState, setAsyncState] = useState<ButtonAsyncState>('idle');

  const emailVerified = Boolean(firebaseUser?.emailVerified || profile?.email_verified);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (asyncState === 'loading') return;
    setError(null);
    setAsyncState('loading');

    try {
      if (tokenInput.trim()) {
        setLocalApiToken(tokenInput.trim());
      }
      await savePreferences({
        preferences: {
          preferred_language: language,
          output_naming_preference: naming,
        },
      });
      markOnboardingComplete();
      setAsyncState('success');
      notify({ title: 'Preferences saved', tone: 'ok' });
      onNavigate('/workspace');
    } catch (err) {
      // If cloud backend is offline in LOCAL mode, allow continuing after saving local token
      if (capabilities?.app_mode === 'LOCAL') {
        markOnboardingComplete();
        onNavigate('/workspace');
        return;
      }
      setAsyncState('error');
      setError(err instanceof Error ? err.message : 'Could not save preferences.');
    }
  };

  return (
    <AuthLayout
      title="Personalize your RingCraft profile"
      subtitle="Set your default audit report language and filename convention."
      onNavigate={onNavigate}
    >
      {!emailVerified && (
        <div className="auth-notice auth-notice--warn" role="status">
          <div className="auth-row-between">
            <Badge tone="ask">Email not verified</Badge>
            <div style={{ display: 'flex', gap: '0.5rem' }}>
              <Button
                size="sm"
                variant="ghost"
                onClick={() =>
                  resendVerificationEmail()
                    .then(() => notify({ title: 'Verification email sent', tone: 'info' }))
                    .catch((err) => notify({ title: err.message, tone: 'stop' }))
                }
              >
                Resend
              </Button>
              <Button
                size="sm"
                variant="subtle"
                onClick={() =>
                  refreshVerificationStatus().then((ok) =>
                    notify({
                      title: ok ? 'Email verified' : 'Still pending verification',
                      tone: ok ? 'ok' : 'ask',
                    }),
                  )
                }
              >
                Check
              </Button>
            </div>
          </div>
          <p style={{ marginTop: '0.5rem' }}>
            Check your inbox for the Firebase verification link.
          </p>
        </div>
      )}

      {error && <ErrorState title="Could not save preferences" message={error} />}

      <form className="auth-form" onSubmit={handleSubmit}>
        <Select
          label="Preferred report language"
          value={language}
          onChange={(e) => setLanguage(e.target.value as 'en' | 'hi')}
          hint="Used for dry-run summaries and post-execution audit reports."
        >
          <option value="en">English (en)</option>
          <option value="hi">हिन्दी — Hindi (hi)</option>
        </Select>

        <Select
          label="Output filename convention"
          value={naming}
          onChange={(e) => setNaming(e.target.value)}
          hint="Applied by AdaptiveWorkflowService when staging generated files."
        >
          <option value="snake_case">snake_case (week4_report.md)</option>
          <option value="kebab-case">kebab-case (week4-report.md)</option>
          <option value="title_case">Title_Case (Week4_Report.md)</option>
        </Select>

        <Input
          label="Local API Token (Optional · Session Only)"
          type="password"
          value={tokenInput}
          onChange={(e) => setTokenInput(e.target.value)}
          placeholder="X-RingCraft-Token for local runtime"
          hint="Stored in browser memory only—never saved to localStorage."
        />

        <div className="auth-row-between">
          <Button
            type="button"
            variant="ghost"
            onClick={() => {
              markOnboardingComplete();
              onNavigate('/workspace');
            }}
          >
            Skip for now
          </Button>
          <Button
            type="submit"
            variant="primary"
            asyncState={asyncState}
            loadingLabel="Saving…"
            successLabel="Saved"
          >
            Save & continue
          </Button>
        </div>
      </form>
    </AuthLayout>
  );
}
