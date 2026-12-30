import { useCallback, useEffect, useState } from 'react';
import { fetchPublicWorkflows, importPublicWorkflowVersion } from '../../api/dashboard';
import type { CloudWorkflowItem } from '../../api/dashboard';
import { ArrowRightIcon, GlobeIcon } from '../../components/Icons';
import AppShell from '../../components/shell/AppShell';
import { useAuth } from '../../context/AuthContext';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CodeText,
  EmptyState,
  Heading,
  Select,
  SkeletonCard,
  Text,
  useToast,
} from '../../design-system';

interface GalleryPageProps {
  onNavigate: (to: string) => void;
}

export default function GalleryPage({ onNavigate }: GalleryPageProps) {
  const { firebaseUser } = useAuth();
  const { notify } = useToast();

  const [category, setCategory] = useState('');
  const [items, setItems] = useState<CloudWorkflowItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [importingId, setImportingId] = useState<string | null>(null);

  const loadGallery = useCallback(async () => {
    setLoading(true);
    try {
      const token = await firebaseUser?.getIdToken();
      if (!token) {
        setItems([]);
        return;
      }
      const data = await fetchPublicWorkflows(token, 25);
      setItems(category ? data.filter((item) => item.category === category) : data);
    } catch {
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [category, firebaseUser]);

  useEffect(() => {
    void loadGallery();
  }, [loadGallery]);

  const handleImport = async (wf: CloudWorkflowItem) => {
    if (!wf.latest_version_id) return;
    setImportingId(wf.workflow_id);
    try {
      const token = await firebaseUser?.getIdToken();
      if (!token) throw new Error('Sign in to import cloud workflows.');
      await importPublicWorkflowVersion(token, wf.workflow_id, wf.latest_version_id);
      notify({ tone: 'ok', title: `Saved "${wf.name}" to your library` });
    } catch (err) {
      notify({
        tone: 'stop',
        title: 'Import failed',
        description: err instanceof Error ? err.message : 'Could not import workflow.',
      });
    } finally {
      setImportingId(null);
    }
  };

  return (
    <AppShell
      currentPath="/gallery"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Cloud Gallery' }]}
      onNavigate={onNavigate}
    >
      <div style={{ display: 'grid', gap: '1.25rem' }}>
        <div className="auth-row-between">
          <div>
            <Text variant="eyebrow">Published Registry</Text>
            <Heading as="h1" size="h2">
              Cloud Workflow Gallery
            </Heading>
            <Text variant="muted">
              Browse immutable published workflows. Drafts remain private; imported workflows always require fresh local permission consent.
            </Text>
          </div>
          <div style={{ minWidth: '12rem' }}>
            <Select
              label="Category"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="">All categories</option>
              <option value="academic">Academic</option>
              <option value="dev">Developer</option>
              <option value="general">General</option>
            </Select>
          </div>
        </div>

        {loading ? (
          <div className="pkg-grid">
            <SkeletonCard />
            <SkeletonCard />
          </div>
        ) : items.length === 0 ? (
          <EmptyState
            icon={<GlobeIcon />}
            title="No published workflows yet"
            description="Publish one of your cloud workflows from the Dashboard to make it discoverable here."
            action={
              <Button variant="primary" onClick={() => onNavigate('/workspace')}>
                Go to Dashboard <ArrowRightIcon />
              </Button>
            }
          />
        ) : (
          <div className="pkg-grid">
            {items.map((wf) => (
              <Card key={wf.workflow_id} variant="elevated">
                <CardHeader>
                  <div className="auth-row-between">
                    <Heading as="h2" size="h4">
                      {wf.name}
                    </Heading>
                    <Badge tone="ok" dot>
                      v{wf.latest_version_number}
                    </Badge>
                  </div>
                  <Text variant="muted">{wf.description || 'Portable RingCraft workflow'}</Text>
                </CardHeader>
                <CardBody>
                  <div style={{ display: 'grid', gap: '0.75rem' }}>
                    <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                      <Badge tone="info">{wf.category}</Badge>
                      <CodeText>{wf.workflow_id.slice(0, 8)}</CodeText>
                    </div>
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={!wf.latest_version_id || importingId === wf.workflow_id}
                      onClick={() => void handleImport(wf)}
                    >
                      {importingId === wf.workflow_id ? 'Importing…' : 'Save to My Library'}
                    </Button>
                  </div>
                </CardBody>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
