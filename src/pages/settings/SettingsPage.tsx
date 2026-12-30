import { useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { fetchCloudStatus } from '../../api/gallery';
import type { CloudStatusResponse } from '../../api/gallery';
import AppShell from '../../components/shell/AppShell';
import { useAuth } from '../../context/AuthContext';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  ErrorState,
  Heading,
  Input,
  Select,
  Text,
  useToast,
} from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface SettingsPageProps {
  onNavigate: (to: string) => void;
}

export default function SettingsPage({ onNavigate }: SettingsPageProps) {
  const {
    firebaseUser,
    profile,
    capabilities,
    localApiToken,
    setLocalApiToken,
    savePreferences,
  } = useAuth();
  const { notify } = useToast();

  const [displayName, setDisplayName] = useState(
    profile?.display_name || firebaseUser?.displayName || '',
  );
  const [language, setLanguage] = useState<'en' | 'hi'>(
    profile?.preferences.preferred_language ?? 'en',
  );
  const [naming, setNaming] = useState(
    profile?.preferences.output_naming_preference ?? 'snake_case',
  );
  const [category, setCategory] = useState(
    profile?.preferences.workflow_category_preference ?? 'general',
  );
  const [tokenDraft, setTokenDraft] = useState(localApiToken);
  const [saveState, setSaveState] = useState<ButtonAsyncState>('idle');
  const [saveError, setSaveError] = useState<string | null>(null);
  const [cloudStatus, setCloudStatus] = useState<CloudStatusResponse | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchCloudStatus(controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) setCloudStatus(res);
      })
      .catch(() => {
        // Backend may be offline
      });
    return () => controller.abort();
  }, []);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    if (saveState === 'loading') return;
    setSaveError(null);
    setSaveState('loading');

    try {
      setLocalApiToken(tokenDraft.trim());
      await savePreferences({
        display_name: displayName.trim() || undefined,
        preferences: {
          preferred_language: language,
          output_naming_preference: naming,
          workflow_category_preference: category,
        },
      });
      setSaveState('success');
      notify({ title: 'Preferences updated', tone: 'ok' });
    } catch (err) {
      setSaveState('error');
      setSaveError(err instanceof Error ? err.message : 'Could not update preferences.');
    }
  };

  return (
    <AppShell
      currentPath="/settings"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Preferences' }]}
      onNavigate={onNavigate}
    >
      <div className="dash-stack">
        <div>
          <Text variant="eyebrow">Profile & Runtime</Text>
          <Heading as="h1" size="h2">
            Preferences & Session
          </Heading>
          <Text variant="lead">
            Manage your cloud profile preferences, Firebase status, and session-only local API
            token.
          </Text>
        </div>

        <div className="dash-two-col">
          <Card variant="elevated">
            <CardHeader>
              <Heading as="h2" size="h4">
                Profile & Execution Preferences
              </Heading>
            </CardHeader>
            <CardBody>
              {saveError && <ErrorState title="Save failed" message={saveError} />}
              <form className="auth-form" onSubmit={handleSave}>
                <Input
                  label="Display name"
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                />
                <Select
                  label="Preferred report language"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as 'en' | 'hi')}
                >
                  <option value="en">English (en)</option>
                  <option value="hi">हिन्दी — Hindi (hi)</option>
                </Select>
                <Select
                  label="Output filename convention"
                  value={naming}
                  onChange={(e) => setNaming(e.target.value)}
                >
                  <option value="snake_case">snake_case</option>
                  <option value="kebab-case">kebab-case</option>
                  <option value="title_case">Title_Case</option>
                </Select>
                <Select
                  label="Default workflow category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  <option value="general">general</option>
                  <option value="submissions">submissions</option>
                  <option value="reports">reports</option>
                </Select>
                <Input
                  label="Local API Token (Session Only)"
                  type="password"
                  value={tokenDraft}
                  onChange={(e) => setTokenDraft(e.target.value)}
                  placeholder="X-RingCraft-Token"
                  hint="Never persisted to localStorage."
                />
                <div>
                  <Button
                    type="submit"
                    variant="primary"
                    asyncState={saveState}
                    loadingLabel="Saving…"
                    successLabel="Saved"
                  >
                    Save Preferences
                  </Button>
                </div>
              </form>
            </CardBody>
          </Card>

          <Card>
            <CardHeader>
              <Heading as="h2" size="h4">
                Firebase & Backend Status
              </Heading>
            </CardHeader>
            <CardBody>
              <dl className="auth-session-grid">
                <div>
                  <dt>App Mode</dt>
                  <dd><Badge tone="cobalt">{capabilities?.app_mode ?? '—'}</Badge></dd>
                </div>
                <div>
                  <dt>Firebase Project Configured</dt>
                  <dd>
                    <Badge tone={cloudStatus?.project_id_configured ? 'ok' : 'ask'}>
                      {cloudStatus ? (cloudStatus.project_id_configured ? 'incursion-ringcraft' : 'Unconfigured') : 'Offline'}
                    </Badge>
                  </dd>
                </div>
                <div>
                  <dt>Admin SDK Initialized</dt>
                  <dd>
                    <Badge tone={cloudStatus?.app_initialized ? 'ok' : 'ask'}>
                      {cloudStatus ? (cloudStatus.app_initialized ? 'Connected' : 'Not initialized') : 'Offline'}
                    </Badge>
                  </dd>
                </div>
                <div>
                  <dt>Storage Bucket</dt>
                  <dd>
                    <Badge tone={cloudStatus?.storage_enabled ? 'ok' : 'neutral'}>
                      {cloudStatus?.storage_enabled ? 'Enabled' : 'Disabled'}
                    </Badge>
                  </dd>
                </div>
              </dl>
            </CardBody>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
