import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import {
  createCloudWorkflow,
  fetchLocalRuns,
  fetchMyCloudLibrary,
  fetchMyCloudWorkflows,
  fetchProvidersStatus,
  fetchPublicWorkflows,
  fetchReadiness,
  fetchRunAuditLogs,
  fetchRunDetail,
  generateSyntheticSandbox,
  importPublicWorkflowVersion,
  publishCloudWorkflow,
} from '../../api/dashboard';
import type {
  AuditLogItem,
  CloudLibraryEntry,
  CloudWorkflowItem,
  ProvidersStatusResponse,
  ReadinessResponse,
  SandboxGenerateResponse,
  WorkflowRunDetail,
  WorkflowRunSummaryRead,
} from '../../api/dashboard';
import { listProfileWorkflows } from '../../api/workflows';
import type { LocalWorkflowSummaryRead } from '../../api/workflows';
import {
  ArrowRightIcon,
  GlobeIcon,
  LayersIcon,
  PackageFileIcon,
  SlidersIcon,
} from '../../components/Icons';
import AppShell from '../../components/shell/AppShell';
import ProfilePlanSelector from '../../components/workflows/ProfilePlanSelector';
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
  Input,
  Modal,
  Odometer,
  Select,
  SkeletonCard,
  SkeletonHandoff,
  SkeletonRow,
  Tabs,
  Text,
  useToast,
} from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface DashboardPageProps {
  onNavigate: (to: string) => void;
}

type ActivityTab = 'workflows' | 'library' | 'discover';

export default function DashboardPage({ onNavigate }: DashboardPageProps) {
  const {
    firebaseUser,
    profile,
    capabilities,
    localApiToken,
    setLocalApiToken,
    selectedLocalProfileId,
    setSelectedLocalProfileId,
  } = useAuth();
  const { notify } = useToast();

  // Remote data states
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [providers, setProviders] = useState<ProvidersStatusResponse | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [myWorkflows, setMyWorkflows] = useState<CloudWorkflowItem[]>([]);
  const [library, setLibrary] = useState<CloudLibraryEntry[]>([]);
  const [publicWorkflows, setPublicWorkflows] = useState<CloudWorkflowItem[]>([]);
  const [pageLimit, setPageLimit] = useState(10);
  const [activeTab, setActiveTab] = useState<ActivityTab>('workflows');

  // Primary action: Synthetic Sandbox Launcher
  const [scenario, setScenario] = useState<'normal' | 'mutated' | 'security'>('normal');
  const [sandboxState, setSandboxState] = useState<ButtonAsyncState>('idle');
  const [lastSandbox, setLastSandbox] = useState<SandboxGenerateResponse | null>(null);
  const [tokenModalOpen, setTokenModalOpen] = useState(false);
  const [tokenDraft, setTokenDraft] = useState(localApiToken);

  // Optimistic Create Cloud Workflow form
  const [newWfName, setNewWfName] = useState('');
  const [newWfCategory, setNewWfCategory] = useState('submissions');
  const [newWfDesc, setNewWfDesc] = useState('');
  const [creatingWf, setCreatingWf] = useState(false);

  // Run Inspector & Local History (real run lookup + paginated logs)
  const [recentRuns, setRecentRuns] = useState<WorkflowRunSummaryRead[]>([]);
  const [localWorkflows, setLocalWorkflows] = useState<LocalWorkflowSummaryRead[]>([]);
  const [historyLoading, setHistoryLoading] = useState(false);
  const [runLoading, setRunLoading] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [runDetail, setRunDetail] = useState<WorkflowRunDetail | null>(null);
  const [runLogs, setRunLogs] = useState<AuditLogItem[]>([]);
  const [logsOffset, setLogsOffset] = useState(0);
  const runAbortRef = useRef<AbortController | null>(null);

  const cloudReady = capabilities?.capabilities?.cloud_workflow_library === 'available';
  const localEnabled = capabilities?.app_mode !== 'CLOUD';

  const loadDashboard = useCallback(
    async (limit: number, signal: AbortSignal) => {
      setLoading(true);
      setLoadError(null);
      try {
        const [provRes, readyRes] = await Promise.allSettled([
          fetchProvidersStatus(signal),
          fetchReadiness(signal),
        ]);

        if (signal.aborted) return;
        if (provRes.status === 'fulfilled') setProviders(provRes.value);
        if (readyRes.status === 'fulfilled') setReadiness(readyRes.value);

        if (firebaseUser && cloudReady) {
          const idToken = await firebaseUser.getIdToken();
          const [wfRes, libRes, pubRes] = await Promise.allSettled([
            fetchMyCloudWorkflows(idToken, limit, signal),
            fetchMyCloudLibrary(idToken, limit, signal),
            fetchPublicWorkflows(idToken, limit, signal),
          ]);
          if (signal.aborted) return;
          if (wfRes.status === 'fulfilled') setMyWorkflows(wfRes.value);
          if (libRes.status === 'fulfilled') setLibrary(libRes.value);
          if (pubRes.status === 'fulfilled') setPublicWorkflows(pubRes.value);
        }
      } catch (err) {
        if (!signal.aborted) {
          setLoadError(err instanceof Error ? err.message : 'Failed to load workspace data.');
        }
      } finally {
        if (!signal.aborted) setLoading(false);
      }
    },
    [firebaseUser, cloudReady],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadDashboard(pageLimit, controller.signal);
    return () => controller.abort();
  }, [loadDashboard, pageLimit]);

  useEffect(() => {
    return () => runAbortRef.current?.abort();
  }, []);

  // Derived real metrics (no fabricated numbers)
  const metrics = useMemo(() => {
    const configuredProviders =
      providers?.providers?.filter((p) => p.configured).length ?? 0;
    const totalProviders = providers?.providers?.length ?? 0;
    return {
      workflowCount: cloudReady ? String(myWorkflows.length) : '—',
      libraryCount: cloudReady ? String(library.length) : '—',
      publicCount: cloudReady ? String(publicWorkflows.length) : '—',
      providerRatio: totalProviders > 0 ? `${configuredProviders}/${totalProviders}` : '—',
    };
  }, [cloudReady, myWorkflows.length, library.length, publicWorkflows.length, providers]);

  const loadLocalActivity = useCallback(
    async (signal?: AbortSignal) => {
      if (!localEnabled || !localApiToken || !selectedLocalProfileId) {
        setRecentRuns([]);
        setLocalWorkflows([]);
        return;
      }
      setHistoryLoading(true);
      try {
        const [runsRes, wfRes] = await Promise.allSettled([
          fetchLocalRuns(localApiToken, selectedLocalProfileId, 15, signal),
          listProfileWorkflows(localApiToken, selectedLocalProfileId, signal),
        ]);
        if (signal?.aborted) return;
        if (runsRes.status === 'fulfilled') setRecentRuns(runsRes.value);
        if (wfRes.status === 'fulfilled') setLocalWorkflows(wfRes.value);
      } finally {
        if (!signal?.aborted) setHistoryLoading(false);
      }
    },
    [localEnabled, localApiToken, selectedLocalProfileId],
  );

  useEffect(() => {
    const controller = new AbortController();
    void loadLocalActivity(controller.signal);
    return () => controller.abort();
  }, [loadLocalActivity]);

  const handleGenerateSandbox = async () => {
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }
    if (sandboxState === 'loading') return;
    setSandboxState('loading');
    try {
      const res = await generateSyntheticSandbox(
        localApiToken,
        scenario,
        selectedLocalProfileId || undefined,
        'workspace',
      );
      setLastSandbox(res);
      setSandboxState('success');
      notify({
        title: `Sandbox created (${res.scenario})`,
        description: res.registered_bindings?.length
          ? `${res.entry_count} entries · auto-bound ${res.registered_bindings.map((b) => b.binding_key).join(', ')}.`
          : `${res.entry_count} synthetic entries ready.`,
        tone: 'ok',
      });
    } catch (err) {
      setSandboxState('error');
      notify({
        title: 'Sandbox generation failed',
        description: err instanceof Error ? err.message : 'Check your local token.',
        tone: 'stop',
      });
    }
  };

  // Optimistic UI: Create Cloud Workflow with rollback on failure & server reconciliation
  const handleCreateWorkflow = async (e: FormEvent) => {
    e.preventDefault();
    if (!firebaseUser || !newWfName.trim() || creatingWf) return;

    const optimisticId = `temp-${Date.now()}`;
    const nowIso = new Date().toISOString();
    const optimisticItem: CloudWorkflowItem = {
      workflow_id: optimisticId,
      owner_uid: firebaseUser.uid,
      name: newWfName.trim(),
      description: newWfDesc.trim(),
      category: newWfCategory,
      visibility: 'PRIVATE',
      publication_status: 'DRAFT',
      latest_version_id: null,
      latest_version_number: 0,
      created_at: nowIso,
      updated_at: nowIso,
    };

    const previous = myWorkflows;
    setMyWorkflows([optimisticItem, ...previous]);
    setCreatingWf(true);

    try {
      const idToken = await firebaseUser.getIdToken();
      const created = await createCloudWorkflow(idToken, {
        name: optimisticItem.name,
        description: optimisticItem.description,
        category: optimisticItem.category,
      });
      // Reconcile optimistic row with authoritative server record
      setMyWorkflows((curr) =>
        curr.map((item) => (item.workflow_id === optimisticId ? created : item)),
      );
      setNewWfName('');
      setNewWfDesc('');
      notify({ title: 'Cloud workflow created', tone: 'ok' });
    } catch (err) {
      // Rollback on failure
      setMyWorkflows(previous);
      notify({
        title: 'Could not create workflow',
        description: err instanceof Error ? err.message : 'Reverted optimistic change.',
        tone: 'stop',
      });
    } finally {
      setCreatingWf(false);
    }
  };

  // Optimistic UI: Publish workflow with rollback on failure
  const handlePublishWorkflow = async (workflowId: string) => {
    if (!firebaseUser) return;
    const previous = myWorkflows;
    setMyWorkflows((curr) =>
      curr.map((wf) =>
        wf.workflow_id === workflowId
          ? { ...wf, visibility: 'PUBLIC', publication_status: 'PUBLISHED' }
          : wf,
      ),
    );

    try {
      const idToken = await firebaseUser.getIdToken();
      const updated = await publishCloudWorkflow(idToken, workflowId);
      setMyWorkflows((curr) =>
        curr.map((wf) => (wf.workflow_id === workflowId ? updated : wf)),
      );
      notify({ title: 'Workflow published to discovery', tone: 'ok' });
    } catch (err) {
      setMyWorkflows(previous);
      notify({
        title: 'Publish failed',
        description: err instanceof Error ? err.message : 'Reverted optimistic status.',
        tone: 'stop',
      });
    }
  };

  // Optimistic UI: Save public workflow version to personal library
  const handleImportToLibrary = async (workflowId: string, versionId: string) => {
    if (!firebaseUser) return;
    const previous = library;
    const optimisticEntry: CloudLibraryEntry = {
      workflow_id: workflowId,
      version_id: versionId,
      source: 'CLOUD',
      added_at: new Date().toISOString(),
    };
    setLibrary([optimisticEntry, ...previous]);

    try {
      const idToken = await firebaseUser.getIdToken();
      await importPublicWorkflowVersion(idToken, workflowId, versionId);
      const refreshed = await fetchMyCloudLibrary(idToken, pageLimit);
      setLibrary(refreshed);
      notify({ title: 'Saved to your library', tone: 'ok' });
    } catch (err) {
      setLibrary(previous);
      notify({
        title: 'Import failed',
        description: err instanceof Error ? err.message : 'Reverted library update.',
        tone: 'stop',
      });
    }
  };

  const inspectSpecificRun = async (targetRunId: string, targetProfileId: string) => {
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }

    runAbortRef.current?.abort();
    const controller = new AbortController();
    runAbortRef.current = controller;

    setRunLoading(true);
    setRunError(null);
    setLogsOffset(0);

    try {
      const [detail, logs] = await Promise.all([
        fetchRunDetail(localApiToken, targetRunId, targetProfileId, controller.signal),
        fetchRunAuditLogs(
          localApiToken,
          targetRunId,
          targetProfileId,
          10,
          0,
          controller.signal,
        ),
      ]);
      if (controller.signal.aborted) return;
      setRunDetail(detail);
      setRunLogs(logs);
    } catch (err) {
      if (!controller.signal.aborted) {
        setRunDetail(null);
        setRunLogs([]);
        setRunError(err instanceof Error ? err.message : 'Could not load run.');
      }
    } finally {
      if (!controller.signal.aborted) setRunLoading(false);
    }
  };

  const loadMoreLogs = async () => {
    if (!localApiToken || !runDetail) return;
    const nextOffset = logsOffset + 10;
    try {
      const more = await fetchRunAuditLogs(
        localApiToken,
        runDetail.run_id,
        runDetail.profile_id,
        10,
        nextOffset,
      );
      setRunLogs((prev) => [...prev, ...more]);
      setLogsOffset(nextOffset);
    } catch (err) {
      notify({
        title: 'Could not load more logs',
        description: err instanceof Error ? err.message : 'Try again.',
        tone: 'stop',
      });
    }
  };

  const displayName = profile?.display_name || firebaseUser?.displayName || 'Builder';

  return (
    <AppShell
      currentPath="/workspace"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Workspace' }]}
      onNavigate={onNavigate}
    >
      <div className="dash-stack">
        {/* 1. Welcome Section */}
        <section className="dash-welcome" aria-label="Welcome">
          <div>
            <Text variant="eyebrow">
              {capabilities?.app_mode ?? 'CLOUD'} Workspace ·{' '}
              {profile?.preferences.preferred_language === 'hi' ? 'हिन्दी (hi)' : 'English (en)'}
            </Text>
            <Heading as="h1" size="h2">
              Welcome back, {displayName}
            </Heading>
            <Text variant="lead">
              Generate an isolated synthetic sandbox, manage portable workflows, and inspect
              verified execution logs.
            </Text>
          </div>
          <div className="dash-welcome-actions">
            {localEnabled && (
              <Button
                variant={localApiToken ? 'subtle' : 'ghost'}
                size="sm"
                onClick={() => {
                  setTokenDraft(localApiToken);
                  setTokenModalOpen(true);
                }}
              >
                {localApiToken ? 'Local Token: Active' : 'Set Local API Token'}
              </Button>
            )}
            <Button variant="primary" size="md" onClick={() => onNavigate('/packages')}>
              Open .ringflow Packages
              <ArrowRightIcon />
            </Button>
          </div>
        </section>

        {loadError && (
          <ErrorState
            title="Could not load workspace telemetry"
            message={loadError}
          />
        )}

        {/* 2. Key Product Metrics (from real APIs) */}
        <section aria-label="Key product metrics">
          <SkeletonHandoff
            loading={loading}
            minHeight="110px"
            skeleton={
              <div className="dash-metrics-grid">
                <SkeletonCard />
                <SkeletonCard />
                <SkeletonCard />
                <SkeletonCard />
              </div>
            }
          >
            <div className="dash-metrics-grid">
              <Card variant="elevated">
                <CardBody>
                  <Text variant="caption">My Cloud Workflows</Text>
                  <p className="dash-metric-val"><Odometer value={metrics.workflowCount} /></p>
                  <Text variant="muted">Private & published drafts</Text>
                </CardBody>
              </Card>
              <Card variant="elevated">
                <CardBody>
                  <Text variant="caption">Saved Library</Text>
                  <p className="dash-metric-val"><Odometer value={metrics.libraryCount} /></p>
                  <Text variant="muted">Imported shared versions</Text>
                </CardBody>
              </Card>
              <Card variant="elevated">
                <CardBody>
                  <Text variant="caption">Community Discover</Text>
                  <p className="dash-metric-val"><Odometer value={metrics.publicCount} /></p>
                  <Text variant="muted">Published public workflows</Text>
                </CardBody>
              </Card>
              <Card variant="elevated">
                <CardBody>
                  <Text variant="caption">Configured LLM Providers</Text>
                  <p className="dash-metric-val"><Odometer value={metrics.providerRatio} /></p>
                  <Text variant="muted">
                    Backend: {readiness?.status ?? 'offline / cloud'}
                  </Text>
                </CardBody>
              </Card>
            </div>
          </SkeletonHandoff>
        </section>

        {/* 3. Main Action (Sandbox Launcher) & Agent/Provider Status */}
        <section className="dash-two-col" aria-label="Primary workflow and agent status">
          <Card variant="elevated">
            <CardHeader>
              <div className="auth-row-between">
                <div>
                  <Text variant="eyebrow">Primary Local Action</Text>
                  <Heading as="h2" size="h4">
                    Synthetic Sandbox Launcher
                  </Heading>
                </div>
                <Badge tone={localEnabled ? 'ok' : 'neutral'}>
                  {localEnabled ? 'LOCAL Ready' : 'CLOUD Only'}
                </Badge>
              </div>
            </CardHeader>
            <CardBody>
              <div style={{ display: 'grid', gap: '1rem' }}>
                <Text variant="muted">
                  Create an isolated synthetic workspace in <CodeText>runtime_data/sandboxes</CodeText> and
                  automatically register verified local bindings for the selected profile (zero permissions granted).
                </Text>
                <ProfilePlanSelector
                  localToken={localApiToken}
                  profileId={selectedLocalProfileId}
                  planId=""
                  showPlanSelect={false}
                  onProfileChange={setSelectedLocalProfileId}
                  onPlanChange={() => {}}
                  onOpenTokenModal={() => {
                    setTokenDraft(localApiToken);
                    setTokenModalOpen(true);
                  }}
                />
                <div className="dash-inline-form">
                  <Select
                    label="Test scenario"
                    value={scenario}
                    onChange={(e) => {
                      setScenario(e.target.value as 'normal' | 'mutated' | 'security');
                      setSandboxState('idle');
                    }}
                  >
                    <option value="normal">normal — Standard DevSubmit layout</option>
                    <option value="mutated">mutated — Moved/renamed report in Downloads</option>
                    <option value="security">security — Out-of-scope policy test</option>
                  </Select>
                  <Button
                    variant="primary"
                    asyncState={sandboxState}
                    loadingLabel="Generating…"
                    successLabel="Sandbox ready"
                    errorLabel="Retry"
                    disabled={!localEnabled}
                    onClick={handleGenerateSandbox}
                  >
                    Generate Sandbox
                  </Button>
                </div>

                {lastSandbox && (
                  <div className="auth-notice auth-notice--ok">
                    <div className="auth-row-between">
                      <div>
                        <Badge tone="ok">{lastSandbox.status}</Badge>{' '}
                        <strong>{lastSandbox.workspace_label || lastSandbox.sandbox_id}</strong>
                      </div>
                      <span>{lastSandbox.entry_count} entries</span>
                    </div>
                    {lastSandbox.registered_bindings && lastSandbox.registered_bindings.length > 0 && (
                      <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginTop: '0.45rem' }}>
                        {lastSandbox.registered_bindings.map((b) => (
                          <Badge key={b.binding_id} tone="info" dot>
                            {b.binding_key}: {b.display_label}
                          </Badge>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardHeader>
              <div className="auth-row-between">
                <div>
                  <Text variant="eyebrow">AI & Policy Readiness</Text>
                  <Heading as="h2" size="h4">
                    Agent Providers & Guards
                  </Heading>
                </div>
                <Badge tone="cobalt">
                  {capabilities?.capabilities?.deterministic_policy_engine === 'available'
                    ? 'Policy Engine Active'
                    : 'Offline'}
                </Badge>
              </div>
            </CardHeader>
            <CardBody>
              <SkeletonHandoff
                loading={loading}
                minHeight="130px"
                skeleton={
                  <div>
                    <SkeletonRow />
                    <SkeletonRow />
                    <SkeletonRow />
                  </div>
                }
              >
                {providers?.providers?.length ? (
                  <ul className="dash-status-list">
                    {providers.providers.map((p) => (
                      <li key={p.provider}>
                        <div>
                          <strong>{p.provider}</strong>
                          <span className="ds-text--muted"> · {p.model}</span>
                        </div>
                        <Badge tone={p.configured ? 'ok' : 'neutral'}>
                          {p.configured ? 'Configured' : 'No API key'}
                        </Badge>
                      </li>
                    ))}
                    <li>
                      <div>
                        <strong>Rings Runtime</strong>
                        <span className="ds-text--muted"> · Official SDK</span>
                      </div>
                      <Badge tone="ask">
                        {capabilities?.capabilities?.rings_integration ?? 'blocked'}
                      </Badge>
                    </li>
                  </ul>
                ) : (
                  <EmptyState
                    title="Backend status unavailable"
                    description="Start the local FastAPI server on port 8000 to inspect live LLM provider and readiness status."
                  />
                )}
              </SkeletonHandoff>
            </CardBody>
          </Card>
        </section>

        {/* 4. Cloud Workflows, Library & Recent Activity (with Optimistic UI & Pagination) */}
        <section aria-label="Workflows and recent activity">
          <Card>
            <CardHeader>
              <div className="auth-row-between">
                <div>
                  <Text variant="eyebrow">Cloud Sync & Activity</Text>
                  <Heading as="h2" size="h4">
                    Workflows & Shared Library
                  </Heading>
                </div>
                <Tabs
                  ariaLabel="Workflow collections"
                  value={activeTab}
                  onChange={setActiveTab}
                  items={[
                    { id: 'workflows', label: `My Workflows (${myWorkflows.length})` },
                    { id: 'library', label: `Library (${library.length})` },
                    { id: 'discover', label: `Discover (${publicWorkflows.length})` },
                  ]}
                />
              </div>
            </CardHeader>

            <CardBody>
              {activeTab === 'workflows' && cloudReady && (
                <form className="dash-create-bar" onSubmit={handleCreateWorkflow}>
                  <Input
                    label="New cloud workflow"
                    placeholder="e.g., Weekly Lab Digest"
                    value={newWfName}
                    onChange={(e) => setNewWfName(e.target.value)}
                    required
                  />
                  <Select
                    label="Category"
                    value={newWfCategory}
                    onChange={(e) => setNewWfCategory(e.target.value)}
                  >
                    <option value="submissions">submissions</option>
                    <option value="reports">reports</option>
                    <option value="general">general</option>
                  </Select>
                  <Input
                    label="Short description"
                    placeholder="Optional summary"
                    value={newWfDesc}
                    onChange={(e) => setNewWfDesc(e.target.value)}
                  />
                  <Button
                    type="submit"
                    variant="primary"
                    asyncState={creatingWf ? 'loading' : 'idle'}
                    loadingLabel="Creating…"
                  >
                    Create Draft
                  </Button>
                </form>
              )}

              <SkeletonHandoff
                loading={loading}
                minHeight="160px"
                skeleton={
                  <div>
                    <SkeletonRow />
                    <SkeletonRow />
                    <SkeletonRow />
                  </div>
                }
              >
                {!cloudReady ? (
                  <EmptyState
                    title="Cloud Firestore is disabled in this environment"
                    description="Enable FIREBASE_ENABLED and FIREBASE_FIRESTORE_ENABLED on the backend to sync and publish cloud workflows."
                  />
                ) : activeTab === 'workflows' ? (
                  myWorkflows.length > 0 ? (
                    <ul className="dash-item-list">
                      {myWorkflows.map((wf) => (
                        <li key={wf.workflow_id}>
                          <div>
                            <strong>{wf.name}</strong>
                            <p className="ds-text--muted">
                              {wf.category} · v{wf.latest_version_number} ·{' '}
                              {wf.description || 'No description'}
                            </p>
                          </div>
                          <div className="dash-row-actions">
                            <Badge tone={wf.visibility === 'PUBLIC' ? 'ok' : 'neutral'}>
                              {wf.publication_status}
                            </Badge>
                            {wf.visibility === 'PRIVATE' && wf.latest_version_number >= 1 && (
                              <Button
                                size="sm"
                                variant="ghost"
                                onClick={() => handlePublishWorkflow(wf.workflow_id)}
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
                      title="No cloud workflows yet"
                      description="Create your first portable workflow draft above or import one from the Discover tab."
                    />
                  )
                ) : activeTab === 'library' ? (
                  library.length > 0 ? (
                    <ul className="dash-item-list">
                      {library.map((entry) => (
                        <li key={`${entry.workflow_id}-${entry.version_id}`}>
                          <div>
                            <CodeText>{entry.workflow_id}</CodeText>
                            <p className="ds-text--muted">
                              Version <CodeText>{entry.version_id}</CodeText> · Source: {entry.source}
                            </p>
                          </div>
                          <Badge tone="info">Saved</Badge>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <EmptyState
                      title="Your saved library is empty"
                      description="Browse published workflows in Discover and save any immutable version to your library."
                    />
                  )
                ) : publicWorkflows.length > 0 ? (
                  <ul className="dash-item-list">
                    {publicWorkflows.map((wf) => (
                      <li key={wf.workflow_id}>
                        <div>
                          <strong>{wf.name}</strong>
                          <p className="ds-text--muted">
                            {wf.category} · v{wf.latest_version_number} ·{' '}
                            {wf.description || 'Published workflow'}
                          </p>
                        </div>
                        {wf.latest_version_id && (
                          <Button
                            size="sm"
                            variant="subtle"
                            onClick={() =>
                              handleImportToLibrary(wf.workflow_id, wf.latest_version_id!)
                            }
                          >
                            Save to Library
                          </Button>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptyState
                    title="No published workflows yet"
                    description="Published community workflows will appear here once shared."
                  />
                )}
              </SkeletonHandoff>

              {cloudReady && pageLimit < 50 && (
                <div style={{ marginTop: '1rem', display: 'flex', justifyContent: 'center' }}>
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => setPageLimit((n) => Math.min(50, n + 10))}
                  >
                    Load more (showing up to {pageLimit})
                  </Button>
                </div>
              )}
            </CardBody>
          </Card>
        </section>

        {/* 5. Recent Run Results & Saved Local Workflows */}
        <section className="dash-two-col" aria-label="Run inspector and shortcuts">
          <Card>
            <CardHeader>
              <div className="auth-row-between">
                <div>
                  <Text variant="eyebrow">Execution & Audit History</Text>
                  <Heading as="h2" size="h4">
                    Recent Local Runs ({recentRuns.length})
                  </Heading>
                </div>
                <Button size="sm" variant="ghost" onClick={() => void loadLocalActivity()} disabled={historyLoading}>
                  {historyLoading ? 'Refreshing…' : 'Refresh'}
                </Button>
              </div>
            </CardHeader>
            <CardBody>
              {recentRuns.length === 0 ? (
                <EmptyState
                  title="No local runs yet"
                  description="Select a local profile, generate a plan in Agent Console, and execute it to inspect logs, reports, and rollback here."
                  action={
                    <Button size="sm" variant="primary" onClick={() => onNavigate('/agents')}>
                      Open Agent Console
                    </Button>
                  }
                />
              ) : (
                <div style={{ display: 'grid', gap: '0.6rem' }}>
                  {recentRuns.slice(0, 6).map((r) => (
                    <div
                      key={r.id}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: '0.75rem',
                        padding: '0.65rem 0.8rem',
                        borderRadius: 'var(--radius-sm)',
                        border: '1px solid var(--line)',
                        background: 'var(--mist)',
                      }}
                    >
                      <div style={{ minWidth: 0 }}>
                        <strong style={{ display: 'block', fontSize: 'var(--text-sm)' }}>
                          {r.workflow_name || 'Workflow'}
                        </strong>
                        <span className="ds-text--caption">
                          {r.started_at ? new Date(r.started_at).toLocaleString() : 'Pending start'}
                          {r.pending_approvals_count > 0 ? ` · ${r.pending_approvals_count} HITL pending` : ''}
                        </span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexShrink: 0 }}>
                        <Badge
                          tone={
                            r.status === 'COMPLETED'
                              ? 'ok'
                              : r.status === 'AWAITING_APPROVAL'
                                ? 'ask'
                                : r.status === 'FAILED'
                                  ? 'stop'
                                  : 'info'
                          }
                        >
                          {r.status}
                        </Badge>
                        <Button
                          size="sm"
                          variant="subtle"
                          onClick={() => void inspectSpecificRun(r.id, r.profile_id)}
                        >
                          {runLoading ? '…' : 'Logs'}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => onNavigate(`/workflows?run_id=${encodeURIComponent(r.id)}`)}
                        >
                          Open
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              <div style={{ marginTop: '1rem' }}>
                {runError && <ErrorState title="Run lookup failed" message={runError} />}
                {runDetail && (
                  <div className="dash-run-summary">
                    <div className="auth-row-between">
                      <CodeText>{runDetail.run_id}</CodeText>
                      <Badge
                        tone={
                          runDetail.status === 'COMPLETED'
                            ? 'ok'
                            : runDetail.status === 'AWAITING_APPROVAL'
                              ? 'ask'
                              : 'info'
                        }
                      >
                        {runDetail.status}
                      </Badge>
                    </div>
                    <p className="ds-text--muted" style={{ marginTop: '0.5rem' }}>
                      {runDetail.steps.length} steps · {runDetail.pending_approvals.length} pending
                      approvals
                    </p>

                    {runLogs.length > 0 && (
                      <ul className="dash-log-list">
                        {runLogs.map((log) => (
                          <li key={log.id}>
                            <Badge tone="neutral">{log.event_type}</Badge>
                            <span>{log.message}</span>
                          </li>
                        ))}
                      </ul>
                    )}

                    {runLogs.length >= 10 && (
                      <Button size="sm" variant="ghost" onClick={loadMoreLogs}>
                        Load more logs
                      </Button>
                    )}
                  </div>
                )}
                {localWorkflows.length > 0 && (
                  <div style={{ marginTop: '1rem', display: 'grid', gap: '0.4rem' }}>
                    <Text variant="eyebrow">Saved Local Workflows ({localWorkflows.length})</Text>
                    {localWorkflows.slice(0, 4).map((wf) => (
                      <div key={wf.id} className="auth-row-between" style={{ fontSize: 'var(--text-xs)' }}>
                        <span>
                          <strong>{wf.name}</strong> ({wf.source})
                        </span>
                        <Badge tone="neutral">{wf.status}</Badge>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </CardBody>
          </Card>

          {/* 6. Feature Shortcuts */}
          <Card>
            <CardHeader>
              <Text variant="eyebrow">Shortcuts</Text>
              <Heading as="h2" size="h4">
                Workspace Areas
              </Heading>
            </CardHeader>
            <CardBody>
              <div className="dash-shortcuts">
                <button type="button" className="dash-shortcut" onClick={() => onNavigate('/workflows')}>
                  <LayersIcon />
                  <div>
                    <strong>Workflows</strong>
                    <span>Plans, dry-runs & approvals</span>
                  </div>
                </button>
                <button type="button" className="dash-shortcut" onClick={() => onNavigate('/packages')}>
                  <PackageFileIcon />
                  <div>
                    <strong>.ringflow Packages</strong>
                    <span>Export, import & install</span>
                  </div>
                </button>
                <button type="button" className="dash-shortcut" onClick={() => onNavigate('/gallery')}>
                  <GlobeIcon />
                  <div>
                    <strong>Cloud Gallery</strong>
                    <span>Discover & share workflows</span>
                  </div>
                </button>
                <button type="button" className="dash-shortcut" onClick={() => onNavigate('/settings')}>
                  <SlidersIcon />
                  <div>
                    <strong>Preferences</strong>
                    <span>English / Hindi & naming rules</span>
                  </div>
                </button>
              </div>
            </CardBody>
          </Card>
        </section>
      </div>

      {/* Session-only Local API Token Modal */}
      <Modal
        open={tokenModalOpen}
        onClose={() => setTokenModalOpen(false)}
        title="Local API Token (Session Only)"
      >
        <div style={{ display: 'grid', gap: '1rem' }}>
          <Text variant="muted">
            Local state-changing endpoints require <CodeText>X-RingCraft-Token</CodeText>. This
            token is kept in React session memory only and is never written to localStorage.
          </Text>
          <Input
            label="X-RingCraft-Token"
            type="password"
            value={tokenDraft}
            onChange={(e) => setTokenDraft(e.target.value)}
            placeholder="Paste token from local FastAPI startup"
          />
          <div className="auth-row-between">
            <Button variant="ghost" onClick={() => setTokenModalOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={() => {
                setLocalApiToken(tokenDraft.trim());
                setTokenModalOpen(false);
                notify({ title: 'Local token updated for this session', tone: 'ok' });
              }}
            >
              Save for session
            </Button>
          </div>
        </div>
      </Modal>
    </AppShell>
  );
}
