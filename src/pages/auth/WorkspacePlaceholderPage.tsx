import { useState } from 'react';
import mark from '../../assets/ringcraft-mark.png';
import wordmark from '../../assets/ringcraft-wordmark.png';
import { useAuth } from '../../context/AuthContext';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CodeText,
  Heading,
  Text,
  useToast,
} from '../../design-system';

interface WorkspacePlaceholderPageProps {
  onNavigate: (to: string) => void;
}

export default function WorkspacePlaceholderPage({
  onNavigate,
}: WorkspacePlaceholderPageProps) {
  const {
    firebaseUser,
    profile,
    capabilities,
    localApiToken,
    resendVerificationEmail,
    refreshVerificationStatus,
    logout,
  } = useAuth();
  const { notify } = useToast();
  const [loggingOut, setLoggingOut] = useState(false);

  const emailVerified = Boolean(firebaseUser?.emailVerified || profile?.email_verified);

  const handleLogout = async () => {
    setLoggingOut(true);
    await logout();
    notify({ title: 'Signed out', tone: 'info' });
    onNavigate('/');
  };

  return (
    <div className="auth-workspace-shell">
      <header className="site-header is-scrolled">
        <div className="container header-row">
          <a
            href="/"
            className="brand"
            onClick={(e) => {
              e.preventDefault();
              onNavigate('/');
            }}
          >
            <img className="logo-blend brand-mark" src={mark} alt="" width={40} height={40} />
            <img className="logo-blend brand-word" src={wordmark} alt="RingCraft" width={118} height={26} />
          </a>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
            <Badge tone="cobalt">{capabilities?.app_mode ?? 'CLOUD'} mode</Badge>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => onNavigate('/onboarding')}
            >
              Preferences
            </Button>
            <Button
              variant="subtle"
              size="sm"
              asyncState={loggingOut ? 'loading' : 'idle'}
              loadingLabel="Signing out…"
              onClick={handleLogout}
            >
              Sign out
            </Button>
          </div>
        </div>
      </header>

      <main className="container" style={{ paddingBlock: '3.5rem', maxWidth: '48rem' }}>
        <Card variant="elevated">
          <CardHeader>
            <div className="auth-row-between">
              <div>
                <Text variant="eyebrow">Authenticated Session</Text>
                <Heading as="h1" size="h3">
                  Welcome, {profile?.display_name || firebaseUser?.displayName || 'User'}
                </Heading>
              </div>
              <Badge tone={emailVerified ? 'ok' : 'ask'} dot>
                {emailVerified ? 'Email verified' : 'Verification pending'}
              </Badge>
            </div>
          </CardHeader>

          <CardBody>
            <dl className="auth-session-grid">
              <div>
                <dt>Email</dt>
                <dd>{profile?.email || firebaseUser?.email || '—'}</dd>
              </div>
              <div>
                <dt>Firebase UID</dt>
                <dd>
                  <CodeText>{profile?.uid || firebaseUser?.uid || '—'}</CodeText>
                </dd>
              </div>
              <div>
                <dt>Preferred language</dt>
                <dd>{profile?.preferences.preferred_language ?? 'en'}</dd>
              </div>
              <div>
                <dt>Naming convention</dt>
                <dd>{profile?.preferences.output_naming_preference ?? 'snake_case'}</dd>
              </div>
              <div>
                <dt>Local API token</dt>
                <dd>{localApiToken ? 'Present in session memory' : 'Not set'}</dd>
              </div>
            </dl>

            {!emailVerified && (
              <div className="auth-notice auth-notice--warn" style={{ marginTop: '1.25rem' }}>
                <p>Verify your email address to complete account verification.</p>
                <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.75rem' }}>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() =>
                      resendVerificationEmail()
                        .then(() => notify({ title: 'Verification email sent', tone: 'info' }))
                        .catch((err) => notify({ title: err.message, tone: 'stop' }))
                    }
                  >
                    Resend email
                  </Button>
                  <Button
                    size="sm"
                    variant="subtle"
                    onClick={() =>
                      refreshVerificationStatus().then((ok) =>
                        notify({
                          title: ok ? 'Email verified' : 'Still pending',
                          tone: ok ? 'ok' : 'ask',
                        }),
                      )
                    }
                  >
                    Refresh status
                  </Button>
                </div>
              </div>
            )}
          </CardBody>
        </Card>
      </main>
    </div>
  );
}
