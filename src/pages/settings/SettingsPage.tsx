import { useState } from 'react';
import type { FormEvent } from 'react';
import AppShell from '../../components/shell/AppShell';
import { useAuth } from '../../context/AuthContext';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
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
  const { profile, firebaseUser, savePreferences, localApiToken, setLocalApiToken } = useAuth();
  const { notify } = useToast();

  const [displayName, setDisplayName] = useState(profile?.display_name || firebaseUser?.displayName || '');
  const [language, setLanguage] = useState<'en' | 'hi'>(profile?.preferences?.preferred_language || 'en');
  const [naming, setNaming] = useState(profile?.preferences?.output_naming_preference || 'snake_case');
  const [category, setCategory] = useState(profile?.preferences?.workflow_category_preference || 'general');
  const [tokenInput, setTokenInput] = useState(localApiToken);
  const [saveState, setSaveState] = useState<ButtonAsyncState>('idle');

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setSaveState('loading');
    try {
      await savePreferences({
        display_name: displayName.trim() || undefined,
        preferences: {
          preferred_language: language,
          theme: 'light',
          output_naming_preference: naming,
          workflow_category_preference: category,
        },
      });
      setSaveState('success');
      notify({ tone: 'ok', title: 'Preferences saved' });
    } catch (err) {
      setSaveState('error');
      notify({
        tone: 'stop',
        title: 'Could not save preferences',
        description: err instanceof Error ? err.message : 'Update failed.',
      });
    }
  };

  return (
    <AppShell
      currentPath="/settings"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Preferences' }]}
      onNavigate={onNavigate}
    >
      <div style={{ display: 'grid', gap: '1.25rem', maxWidth: '46rem' }}>
        <div>
          <Text variant="eyebrow">Personalisation</Text>
          <Heading as="h1" size="h2">
            Preferences & Local Session
          </Heading>
          <Text variant="muted">
            Configure bilingual report language, output naming conventions, and your session-only local runtime token.
          </Text>
        </div>

        <Card variant="elevated">
          <CardHeader>
            <div className="auth-row-between">
              <Heading as="h2" size="h4">
                Workflow Personalisation
              </Heading>
              <Badge tone="info" dot>
                Synced to Cloud Profile
              </Badge>
            </div>
          </CardHeader>
          <CardBody>
            <form onSubmit={handleSave} style={{ display: 'grid', gap: '1rem' }}>
              <Input
                label="Display Name"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
                placeholder="Your name"
              />
              <div className="dash-two-col">
                <Select
                  label="Preferred Report Language"
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as 'en' | 'hi')}
                >
                  <option value="en">English (en)</option>
                  <option value="hi">Hindi (हिन्दी)</option>
                </Select>
                <Select
                  label="Output Naming Convention"
                  value={naming}
                  onChange={(e) => setNaming(e.target.value)}
                >
                  <option value="snake_case">snake_case</option>
                  <option value="kebab-case">kebab-case</option>
                  <option value="title_case">Title Case</option>
                </Select>
              </div>
              <Select
                label="Default Workflow Category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
              >
                <option value="general">General</option>
                <option value="academic">Academic / Submissions</option>
                <option value="dev">Developer Automation</option>
              </Select>
              <div>
                <Button type="submit" variant="primary" asyncState={saveState} loadingLabel="Saving…">
                  Save Preferences
                </Button>
              </div>
            </form>
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <Heading as="h2" size="h4">
              Local Runtime Token (Session Memory Only)
            </Heading>
            <Text variant="muted">
              Used for X-RingCraft-Token authentication against http://127.0.0.1:8000. Never persisted to disk or cloud.
            </Text>
          </CardHeader>
          <CardBody>
            <div className="dash-create-bar">
              <Input
                label="X-RingCraft-Token"
                type="password"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="Paste local token"
              />
              <Button
                variant="subtle"
                onClick={() => {
                  setLocalApiToken(tokenInput.trim());
                  notify({ tone: 'ok', title: 'Session token updated' });
                }}
              >
                Update Token
              </Button>
            </div>
          </CardBody>
        </Card>
      </div>
    </AppShell>
  );
}
