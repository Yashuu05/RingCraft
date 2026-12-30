import { useEffect, useState } from 'react';
import {
  fetchMyCloudWorkflows,
  publishCloudWorkflow,
} from '../../api/dashboard';
import type { CloudLibraryEntry, CloudWorkflowItem } from '../../api/dashboard';
import {
  discoverCloudWorkflows,
  fetchCloudLibrary,
  importSharedCloudVersion,
  inspectPublicWorkflowVersion,
} from '../../api/gallery';
import type { CloudWorkflowVersionRead } from '../../api/gallery';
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
  ErrorState,
  Heading,
  Modal,
  Select,
  SkeletonCard,
  SkeletonHandoff,
  Tabs,
  Text,
  useToast,
} from '../../design-system';

interface GalleryPageProps {
  onNavigate: (to: string) => void;
}

export default function GalleryPage({ onNavigate }: GalleryPageProps) {
  const { firebaseUser, capabilities } = useAuth();
  const { notify } = useToast();

  const [tab, setTab] = useState<'discover' | 'library' | 'mine'>('discover');
  const [category, setCategory] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [publicItems, setPublicItems] = useState<CloudWorkflowItem[]>([]);
  const [libraryItems, setLibraryItems] = useState<CloudLibraryEntry[]>([]);
  const [myItems, setMyItems] = useState<CloudWorkflowItem[]>([]);

  const [inspectOpen, setInspectOpen] = useState(false);
  const [inspectedVersion, setInspectedVersion] = useState<CloudWorkflowVersionRead | null>(null);

  const cloudReady = capabilities?.capabilities?.cloud_publication === 'available';

  useEffect(() => {
    if (!firebaseUser || !cloudReady) {
      setLoading(false);
      return;
    }

    const controller = new AbortController();
    setLoading(true);
    setError(null);

    firebaseUser
      .getIdToken()
      .then((token) =>
        Promise.all([
          discoverCloudWorkflows(token, category || undefined, 25, controller.signal),
          fetchCloudLibrary(token, 25, controller.signal),
          fetchMyCloudWorkflows(token, 25, controller.signal),
        ]),
      )
      .then(([pub, lib, mine]) => {
        if (controller.signal.aborted) return;
        setPublicItems(pub);
        setLibraryItems(lib);
        setMyItems(mine);
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load Cloud Gallery.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => controller.abort();
  }, [firebaseUser, cloudReady, category]);

  const handleInspect = async (workflowId: string, versionId: string) => {
    if (!firebaseUser) return;
    try {
      const token = await firebaseUser.getIdToken();
      const ver = await inspectPublicWorkflowVersion(token, workflowId, versionId);
      setInspectedVersion(ver);
      setInspectOpen(true);
    } catch (err) {
      notify({
        title: 'Could not inspect version',
        description: err instanceof Error ? err.message : 'Try again.',
        tone: 'stop',
      });
    }
  };

  const handleImport = async (workflowId: string, versionId: string) => {
    if (!firebaseUser) return;
    const previous = libraryItems;
    setLibraryItems([
      { workflow_id: workflowId, version_id: versionId, source: 'CLOUD', added_at: new Date().toISOString() },
      ...previous,
    ]);
    try {
      const token = await firebaseUser.getIdToken();
      await importSharedCloudVersion(token, workflowId, versionId);
      const refreshed = await fetchCloudLibrary(token, 25);
      setLibraryItems(refreshed);
      notify({ title: 'Imported to your library', tone: 'ok' });
    } catch (err) {
      setLibraryItems(previous);
      notify({
        title: 'Import failed',
        description: err instanceof Error ? err.message : 'Reverted library change.',
        tone: 'stop',
      });
    }
  };

  const handlePublish = async (workflowId: string) => {
    if (!firebaseUser) return;
    const previous = myItems;
    setMyItems((curr) =>
      curr.map((w) =>
        w.workflow_id === workflowId
          ? { ...w, visibility: 'PUBLIC', publication_status: 'PUBLISHED' }
          : w,
      ),
    );
    try {
      const token = await firebaseUser.getIdToken();
      const updated = await publishCloudWorkflow(token, workflowId);
      setMyItems((curr) => curr.map((w) => (w.workflow_id === workflowId ? updated : w)));
      notify({ title: 'Workflow published', tone: 'ok' });
    } catch (err) {
      setMyItems(previous);
      notify({
        title: 'Publish failed',
        description: err instanceof Error ? err.message : 'Reverted.',
        tone: 'stop',
      });
    }
  };

  return (
    <AppShell
      currentPath="/gallery"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Cloud Gallery' }]}
      onNavigate={onNavigate}
    >
      <div className="dash-stack">
        <div className="auth-row-between">
          <div>
            <Text variant="eyebrow">Firebase Cloud Sharing</Text>
            <Heading as="h1" size="h2">
              Community Workflow Gallery
            </Heading>
            <Text variant="lead">
              Discover published immutable workflows, inspect their tools and bindings, and save
              them to your personal library.
            </Text>
          </div>
          <Tabs
            ariaLabel="Gallery views"
            value={tab}
            onChange={setTab}
            items={[
              { id: 'discover', label: `Discover (${publicItems.length})` },
              { id: 'library', label: `Library (${libraryItems.length})` },
              { id: 'mine', label: `My Workflows (${myItems.length})` },
            ]}
          />
        </div>

        {!cloudReady ? (
          <EmptyState
            title="Cloud Gallery is unavailable"
            description="Ensure FIREBASE_ENABLED, FIREBASE_AUTH_ENABLED, and FIREBASE_FIRESTORE_ENABLED are active on the backend."
          />
        ) : (
          <>
            {tab === 'discover' && (
              <div style={{ maxWidth: '18rem' }}>
                <Select
                  label="Filter by category"
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                >
                  <option value="">All categories</option>
                  <option value="submissions">submissions</option>
                  <option value="reports">reports</option>
                  <option value="general">general</option>
                </Select>
              </div>
            )}

            {error && <ErrorState title="Gallery error" message={error} />}

            <SkeletonHandoff
              loading={loading}
              minHeight="160px"
              skeleton={
                <div className="dash-two-col">
                  <SkeletonCard />
                  <SkeletonCard />
                </div>
              }
            >
              {tab === 'discover' ? (
                publicItems.length > 0 ? (
                  <div className="dash-two-col">
                    {publicItems.map((wf) => (
                      <Card key={wf.workflow_id} variant="interactive">
                        <CardHeader>
                          <div className="auth-row-between">
                            <strong>{wf.name}</strong>
                            <Badge tone="ok">{wf.category}</Badge>
                          </div>
                        </CardHeader>
                        <CardBody>
                          <p className="ds-text--muted">
                            {wf.description || 'No description provided.'}
                          </p>
                          <div className="auth-row-between" style={{ marginTop: '1rem' }}>
                            <span className="ds-text--caption">v{wf.latest_version_number}</span>
                            {wf.latest_version_id && (
                              <div style={{ display: 'flex', gap: '0.5rem' }}>
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => handleInspect(wf.workflow_id, wf.latest_version_id!)}
                                >
                                  Inspect
                                </Button>
                                <Button
                                  size="sm"
                                  variant="primary"
                                  onClick={() => handleImport(wf.workflow_id, wf.latest_version_id!)}
                                >
                                  Save to Library
                                </Button>
                              </div>
                            )}
                          </div>
                        </CardBody>
                      </Card>
                    ))}
                  </div>
                ) : (
                  <EmptyState
                    title="No published workflows found"
                    description="Publish a versioned workflow from your own list to share it in the gallery."
                  />
                )
              ) : tab === 'library' ? (
                libraryItems.length > 0 ? (
                  <ul className="dash-item-list">
                    {libraryItems.map((entry) => (
                      <li key={`${entry.workflow_id}-${entry.version_id}`}>
                        <div>
                          <CodeText>{entry.workflow_id}</CodeText>
                          <p className="ds-text--muted">
                            Version <CodeText>{entry.version_id}</CodeText> · {entry.source}
                          </p>
                        </div>
                        <Badge tone="info">Saved</Badge>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState
                    title="Library is empty"
                    description="Save any published workflow from the Discover tab."
                  />
                )
              ) : myItems.length > 0 ? (
                <ul className="dash-item-list">
                  {myItems.map((wf) => (
                    <li key={wf.workflow_id}>
                      <div>
                        <strong>{wf.name}</strong>
                        <p className="ds-text--muted">
                          {wf.category} · v{wf.latest_version_number}
                        </p>
                      </div>
                      <div className="dash-row-actions">
                        <Badge tone={wf.visibility === 'PUBLIC' ? 'ok' : 'neutral'}>
                          {wf.publication_status}
                        </Badge>
                        {wf.visibility === 'PRIVATE' && wf.latest_version_number >= 1 && (
                          <Button
                            size="sm"
                            variant="primary"
                            onClick={() => handlePublish(wf.workflow_id)}
                          >
                            Publish
                          </Button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState
                  title="No cloud workflows created"
                  description="Create a workflow draft from the Workspace dashboard first."
                />
              )}
            </SkeletonHandoff>
          </>
        )}
      </div>

      <Modal
        open={inspectOpen}
        onClose={() => setInspectOpen(false)}
        title="Immutable Cloud Workflow Version"
      >
        {inspectedVersion && (
          <div style={{ display: 'grid', gap: '0.9rem' }}>
            <dl className="auth-session-grid">
              <div>
                <dt>Version</dt>
                <dd>v{inspectedVersion.version_number}</dd>
              </div>
              <div>
                <dt>Content Hash</dt>
                <dd><CodeText>{inspectedVersion.content_hash.slice(0, 16)}…</CodeText></dd>
              </div>
              <div>
                <dt>Tools</dt>
                <dd>
                  {Array.from(
                    new Set(
                      (inspectedVersion.portable_definition?.steps_template ?? [])
                        .map((s) => s.action)
                        .filter(Boolean),
                    ),
                  ).join(', ') || '—'}
                </dd>
              </div>
              <div>
                <dt>Bindings</dt>
                <dd>
                  {(inspectedVersion.portable_definition?.required_binding_keys ?? []).join(', ') || '—'}
                </dd>
              </div>
            </dl>
            <div>
              <strong className="ds-text--caption">Goal Template</strong>
              <p className="ds-text--muted">
                {inspectedVersion.portable_definition?.goal_template || '—'}
              </p>
            </div>
          </div>
        )}
      </Modal>
    </AppShell>
  );
}
