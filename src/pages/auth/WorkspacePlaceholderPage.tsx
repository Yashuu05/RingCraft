import AppShell from '../../components/shell/AppShell';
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
  currentPath: string;
  sectionTitle: string;
  sectionDescription: string;
  onNavigate: (to: string) => void;
}

export default function WorkspacePlaceholderPage({
  currentPath,
  sectionTitle,
  sectionDescription,
  onNavigate,
}: WorkspacePlaceholderPageProps) {
  const {
    firebaseUser,
    profile,
    localApiToken,
    resendVerificationEmail,
    refreshVerificationStatus,
  } = useAuth();
  const { notify } = useToast();

  const emailVerified = Boolean(firebaseUser?.emailVerified || profile?.email_verified);

  return (
    <AppShell
      currentPath={currentPath}
      breadcrumbs={[
        { label: 'RingCraft', href: '/workspace' },
        { label: sectionTitle },
      ]}
      onNavigate={onNavigate}
    >
      <div style={{ display: 'grid', gap: '1.5rem' }}>
        <div>
          <Text variant="eyebrow">Authenticated Shell</Text>
          <Heading as="h1" size="h2">
            {sectionTitle}
          </Heading>
          <Text variant="lead">{sectionDescription}</Text>
        </div>

        <Card variant="elevated">
          <CardHeader>
            <div className="auth-row-between">
              <div>
                <Heading as="h2" size="h4">
                  Session & Profile Summary
                </Heading>
                <Text variant="muted">
                  Ready for the next phase of dashboard and workflow screens.
                </Text>
              </div>
              <Badge tone={emailVerified ? 'ok' : 'ask'} dot>
                {emailVerified ? 'Email verified' : 'Verification pending'}
              </Badge>
            </div>
          </CardHeader>

          <CardBody>
            <dl className="auth-session-grid">
              <div>
                <dt>Display name</dt>
                <dd>{profile?.display_name || firebaseUser?.displayName || '—'}</dd>
              </div>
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
                <div style={{ display: 'flex', gap: '0.6rem', marginTop: '0.5rem' }}>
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
      </div>
    </AppShell>
  );
}
