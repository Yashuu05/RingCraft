import { useCallback, useEffect, useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import {
  exportWorkflowPackage,
  importWorkflowPackage,
  installWorkflowPackage,
} from '../../api/packages';
import type {
  PackageExportResponse,
  PackageImportResponse,
  PackageInstallResponse,
} from '../../api/packages';
import { listProfileWorkflows } from '../../api/workflows';
import type { LocalWorkflowSummaryRead } from '../../api/workflows';
import AppShell from '../../components/shell/AppShell';
import ProfilePlanSelector from '../../components/workflows/ProfilePlanSelector';
import { useAuth } from '../../context/AuthContext';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CheckmarkDraw,
  CodeText,
  EmptyState,
  ErrorState,
  Heading,
  Input,
  Modal,
  ProgressBar,
  Select,
  Tabs,
  Text,
  Textarea,
  useToast,
} from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface PackagesPageProps {
  onNavigate: (to: string) => void;
}

export default function PackagesPage({ onNavigate }: PackagesPageProps) {
  const {
    capabilities,
    localApiToken,
    setLocalApiToken,
    selectedLocalProfileId,
    setSelectedLocalProfileId,
  } = useAuth();
  const { notify } = useToast();

  const [tab, setTab] = useState<'import' | 'export'>('import');
  const [tokenModalOpen, setTokenModalOpen] = useState(false);
  const [tokenDraft, setTokenDraft] = useState(localApiToken);

  // Import & Install state
  const [importProfileId, setImportProfileId] = useState(selectedLocalProfileId);
  const [packageBase64, setPackageBase64] = useState('');
  const [selectedFile, setSelectedFile] = useState<{ name: string; size: number } | null>(null);
  const [uploadStage, setUploadStage] = useState<
    'idle' | 'reading' | 'validated' | 'uploading' | 'completed' | 'failed'
  >('idle');
  const [readProgress, setReadProgress] = useState<number | undefined>(undefined);
  const [importState, setImportState] = useState<ButtonAsyncState>('idle');
  const [importError, setImportError] = useState<string | null>(null);
  const [imported, setImported] = useState<PackageImportResponse | null>(null);
  const [goalOverride, setGoalOverride] = useState('');
  const [installState, setInstallState] = useState<ButtonAsyncState>('idle');
  const [installed, setInstalled] = useState<PackageInstallResponse | null>(null);

  // Export state
  const [exportProfileId, setExportProfileId] = useState(selectedLocalProfileId);
  const [localWorkflows, setLocalWorkflows] = useState<LocalWorkflowSummaryRead[]>([]);
  const [exportVersionId, setExportVersionId] = useState('');
  const [exportName, setExportName] = useState('');
  const [exportState, setExportState] = useState<ButtonAsyncState>('idle');
  const [exportError, setExportError] = useState<string | null>(null);
  const [exported, setExported] = useState<PackageExportResponse | null>(null);

  const loadLocalWorkflows = useCallback(async () => {
    if (!localApiToken || !exportProfileId) {
      setLocalWorkflows([]);
      setExportVersionId('');
      return;
    }
    try {
      const wfs = await listProfileWorkflows(localApiToken, exportProfileId);
      setLocalWorkflows(wfs);
      const firstVer = wfs.flatMap((w) => w.versions)[0]?.id ?? '';
      setExportVersionId((prev) =>
        wfs.some((w) => w.versions.some((v) => v.id === prev)) ? prev : firstVer,
      );
    } catch {
      setLocalWorkflows([]);
    }
  }, [localApiToken, exportProfileId]);

  useEffect(() => {
    void loadLocalWorkflows();
  }, [loadLocalWorkflows]);

  const packagesAvailable = capabilities?.capabilities?.package_import === 'available';

  const MAX_PACKAGE_BYTES = 10 * 1024 * 1024;

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImportError(null);
    setImported(null);
    setInstalled(null);
    setSelectedFile({ name: file.name, size: file.size });

    if (!/\.(ringflow|zip)$/i.test(file.name)) {
      setUploadStage('failed');
      setImportError('Invalid file type. Select a .ringflow or .zip package.');
      return;
    }
    if (file.size === 0) {
      setUploadStage('failed');
      setImportError('Selected file is empty.');
      return;
    }
    if (file.size > MAX_PACKAGE_BYTES) {
      setUploadStage('failed');
      setImportError('Package exceeds the 10 MiB size limit.');
      return;
    }

    setUploadStage('reading');
    setReadProgress(0);
    const reader = new FileReader();
    reader.onprogress = (evt) => {
      if (evt.lengthComputable && evt.total > 0) {
        setReadProgress(Math.round((evt.loaded / evt.total) * 100));
      }
    };
    reader.onload = () => {
      const result = String(reader.result || '');
      const b64 = result.includes(',') ? result.split(',')[1] : result;
      setPackageBase64(b64);
      setReadProgress(100);
      setUploadStage('validated');
      setImportState('idle');
    };
    reader.onerror = () => {
      setUploadStage('failed');
      setImportError('Could not read the selected file.');
    };
    reader.readAsDataURL(file);
  };

  const handleImport = async (e: FormEvent) => {
    e.preventDefault();
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }
    if (!importProfileId.trim() || !packageBase64.trim()) {
      setImportError('Provide both a target Local Profile ID and a .ringflow package.');
      return;
    }
    setImportError(null);
    setImportState('loading');
    setUploadStage('uploading');
    setInstalled(null);
    try {
      const res = await importWorkflowPackage(localApiToken, {
        profile_id: importProfileId.trim(),
        package_base64: packageBase64.trim(),
        source_type: 'LOCAL',
      });
      setImported(res);
      setImportState('success');
      setUploadStage('completed');
      notify({ title: 'Package validated & imported', tone: 'ok' });
    } catch (err) {
      setImportState('error');
      setUploadStage('failed');
      setImportError(err instanceof Error ? err.message : 'Package import failed.');
    }
  };

  const handleInstall = async () => {
    if (!localApiToken || !imported) return;
    setInstallState('loading');
    try {
      const res = await installWorkflowPackage(localApiToken, {
        profile_id: importProfileId.trim(),
        workflow_version_id: imported.workflow_version_id,
        goal_override: goalOverride.trim() || undefined,
      });
      setInstalled(res);
      setInstallState('success');
      notify({ title: `Install status: ${res.status}`, tone: res.execution_plan_id ? 'ok' : 'ask' });
    } catch (err) {
      setInstallState('error');
      notify({
        title: 'Install failed',
        description: err instanceof Error ? err.message : 'Could not install workflow.',
        tone: 'stop',
      });
    }
  };

  const handleExport = async (e: FormEvent) => {
    e.preventDefault();
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }
    if (!exportProfileId.trim() || !exportVersionId.trim()) {
      setExportError('Provide both Local Profile ID and Workflow Version ID.');
      return;
    }
    setExportError(null);
    setExportState('loading');
    try {
      const res = await exportWorkflowPackage(localApiToken, {
        profile_id: exportProfileId.trim(),
        workflow_version_id: exportVersionId.trim(),
        package_name: exportName.trim() || undefined,
      });
      setExported(res);
      setExportState('success');
      notify({ title: 'Exported .ringflow package', tone: 'ok' });
    } catch (err) {
      setExportState('error');
      setExportError(err instanceof Error ? err.message : 'Package export failed.');
    }
  };

  const downloadExported = () => {
    if (!exported) return;
    const bytes = Uint8Array.from(atob(exported.package_base64), (c) => c.charCodeAt(0));
    const blob = new Blob([bytes], { type: 'application/zip' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${exported.package_name.replace(/[^a-zA-Z0-9_.-]/g, '_')}.ringflow`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell
      currentPath="/packages"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Packages (.ringflow)' }]}
      onNavigate={onNavigate}
    >
      <div className="dash-stack">
        <div className="auth-row-between">
          <div>
            <Text variant="eyebrow">Single-File Portability</Text>
            <Heading as="h1" size="h2">
              .ringflow Packages
            </Heading>
            <Text variant="lead">
              Export portable workflow bundles with zero private paths or credentials, and import
              or install them onto any profile with fresh permission consent.
            </Text>
          </div>
          <div style={{ display: 'flex', gap: '0.65rem', alignItems: 'center' }}>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setTokenDraft(localApiToken);
                setTokenModalOpen(true);
              }}
            >
              {localApiToken ? 'Local Token: Active' : 'Set Local Token'}
            </Button>
            <Tabs
              ariaLabel="Package mode"
              value={tab}
              onChange={setTab}
              items={[
                { id: 'import', label: 'Import & Install' },
                { id: 'export', label: 'Export .ringflow' },
              ]}
            />
          </div>
        </div>

        {!packagesAvailable ? (
          <EmptyState
            title="Package operations are disabled in CLOUD mode"
            description="Export, import, and local profile installation require APP_MODE=LOCAL."
          />
        ) : tab === 'import' ? (
          <div style={{ display: 'grid', gap: '1.25rem' }}>
            <Card>
              <CardHeader>
                <Heading as="h2" size="h4">
                  Import & Validate .ringflow Bundle
                </Heading>
              </CardHeader>
              <CardBody>
                {importError && <ErrorState title="Import error" message={importError} />}
                <form className="auth-form" onSubmit={handleImport}>
                  <ProfilePlanSelector
                    localToken={localApiToken}
                    profileId={importProfileId}
                    planId=""
                    showPlanSelect={false}
                    onProfileChange={(next) => {
                      setImportProfileId(next);
                      setExportProfileId(next);
                      setSelectedLocalProfileId(next);
                    }}
                    onPlanChange={() => {}}
                    onOpenTokenModal={() => {
                      setTokenDraft(localApiToken);
                      setTokenModalOpen(true);
                    }}
                  />
                  <div className="ds-field">
                    <label className="ds-label" htmlFor="ringflow-file">
                      Select .ringflow file
                    </label>
                    <input
                      id="ringflow-file"
                      type="file"
                      accept=".ringflow,.zip"
                      className="ds-input"
                      onChange={handleFileChange}
                    />
                  </div>
                  {selectedFile && (
                    <div className="auth-notice" style={{ background: 'var(--mist)', marginBottom: 0 }}>
                      <div className="auth-row-between">
                        <span>
                          <strong>{selectedFile.name}</strong> ({selectedFile.size.toLocaleString()} bytes)
                        </span>
                        <Badge
                          tone={
                            uploadStage === 'completed'
                              ? 'ok'
                              : uploadStage === 'failed'
                                ? 'stop'
                                : uploadStage === 'uploading' || uploadStage === 'reading'
                                  ? 'info'
                                  : 'cobalt'
                          }
                        >
                          {uploadStage === 'reading'
                            ? 'Reading file…'
                            : uploadStage === 'validated'
                              ? 'File validated'
                              : uploadStage === 'uploading'
                                ? 'Uploading & verifying…'
                                : uploadStage === 'completed'
                                  ? 'Upload completed'
                                  : uploadStage === 'failed'
                                    ? 'Upload failed'
                                    : 'Selected'}
                        </Badge>
                      </div>
                      {uploadStage === 'reading' && (
                        <ProgressBar value={readProgress} label="Reading package file" />
                      )}
                      {uploadStage === 'uploading' && (
                        <ProgressBar label="Uploading package to backend" />
                      )}
                      {uploadStage === 'completed' && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                          <CheckmarkDraw size={32} label="Package uploaded" />
                          <span>Package uploaded and verified by the backend.</span>
                        </div>
                      )}
                    </div>
                  )}
                  <Textarea
                    label="Or paste base64 package payload"
                    rows={3}
                    value={packageBase64}
                    onChange={(e) => setPackageBase64(e.target.value)}
                    placeholder="UEsDBBQAAAA..."
                    required
                  />
                  <div>
                    <Button
                      type="submit"
                      variant="primary"
                      asyncState={importState}
                      loadingLabel="Validating…"
                      successLabel="Imported"
                    >
                      Validate & Import
                    </Button>
                  </div>
                </form>
              </CardBody>
            </Card>

            {imported && (
              <Card variant="elevated">
                <CardHeader>
                  <div className="auth-row-between">
                    <div>
                      <Text variant="eyebrow">Validated Manifest</Text>
                      <Heading as="h3" size="h4">
                        {imported.manifest.package_name}
                      </Heading>
                    </div>
                    <Badge tone="ok">{imported.validation_status}</Badge>
                  </div>
                </CardHeader>
                <CardBody>
                  <div style={{ display: 'grid', gap: '1rem' }}>
                    <p className="ds-text--muted">
                      {imported.manifest.description || 'No description'}
                    </p>
                    <dl className="auth-session-grid">
                      <div>
                        <dt>Workflow Version ID</dt>
                        <dd><CodeText>{imported.workflow_version_id}</CodeText></dd>
                      </div>
                      <div>
                        <dt>Tools</dt>
                        <dd>{imported.manifest.supported_tools.join(', ') || '—'}</dd>
                      </div>
                      <div>
                        <dt>Required Bindings</dt>
                        <dd>{imported.manifest.required_binding_keys.join(', ') || '—'}</dd>
                      </div>
                      <div>
                        <dt>Checksum</dt>
                        <dd><CodeText>{imported.package_checksum.slice(0, 16)}…</CodeText></dd>
                      </div>
                    </dl>

                    <div className="dash-inline-form">
                      <Input
                        label="Optional goal override"
                        value={goalOverride}
                        onChange={(e) => setGoalOverride(e.target.value)}
                        placeholder="Leave blank to use workflow default goal"
                      />
                      <Button
                        variant="primary"
                        asyncState={installState}
                        loadingLabel="Installing…"
                        successLabel="Installed"
                        onClick={handleInstall}
                      >
                        Install & Draft Plan
                      </Button>
                    </div>

                    {installed && (
                      <div className="auth-notice auth-notice--ok">
                        <div className="auth-row-between">
                          <Badge tone="ok">{installed.status}</Badge>
                          {installed.execution_plan_id && (
                            <CodeText>{installed.execution_plan_id}</CodeText>
                          )}
                        </div>
                        {installed.execution_plan_id ? (
                          <div className="auth-row-between">
                            <span>
                              Draft ExecutionPlan created (fresh consent required before running).
                            </span>
                            <Button
                              size="sm"
                              variant="primary"
                              onClick={() => {
                                try {
                                  if (installed.execution_plan_id) {
                                    sessionStorage.setItem('ringcraft:selected_plan_id', installed.execution_plan_id);
                                  }
                                } catch {
                                  // ignore
                                }
                                onNavigate('/workflows');
                              }}
                            >
                              Open in Workflows
                            </Button>
                          </div>
                        ) : (
                          <p>{installed.errors.join(', ') || installed.clarification_requirements.join(', ')}</p>
                        )}
                      </div>
                    )}
                  </div>
                </CardBody>
              </Card>
            )}
          </div>
        ) : (
          <Card>
            <CardHeader>
              <Heading as="h2" size="h4">
                Export Portable .ringflow Archive
              </Heading>
            </CardHeader>
            <CardBody>
              {exportError && <ErrorState title="Export error" message={exportError} />}
              <form className="auth-form" onSubmit={handleExport}>
                <ProfilePlanSelector
                  localToken={localApiToken}
                  profileId={exportProfileId}
                  planId=""
                  showPlanSelect={false}
                  onProfileChange={(next) => {
                    setExportProfileId(next);
                    setImportProfileId(next);
                    setSelectedLocalProfileId(next);
                  }}
                  onPlanChange={() => {}}
                  onOpenTokenModal={() => {
                    setTokenDraft(localApiToken);
                    setTokenModalOpen(true);
                  }}
                />
                <Select
                  label="Saved Local Workflow & Version"
                  value={exportVersionId}
                  onChange={(e) => setExportVersionId(e.target.value)}
                  disabled={localWorkflows.length === 0}
                  required
                >
                  {localWorkflows.length === 0 ? (
                    <option value="">No saved local workflows for this profile</option>
                  ) : (
                    localWorkflows.flatMap((wf) =>
                      wf.versions.map((ver) => (
                        <option key={ver.id} value={ver.id}>
                          {wf.name} — v{ver.version_number} ({wf.source})
                        </option>
                      )),
                    )
                  )}
                </Select>
                <Input
                  label="Package Name (optional)"
                  placeholder="devsubmit_digest"
                  value={exportName}
                  onChange={(e) => setExportName(e.target.value)}
                />
                <div>
                  <Button
                    type="submit"
                    variant="primary"
                    asyncState={exportState}
                    loadingLabel="Exporting…"
                    successLabel="Exported"
                  >
                    Export .ringflow
                  </Button>
                </div>
              </form>

              {exported && (
                <div className="auth-notice auth-notice--ok" style={{ marginTop: '1.25rem' }}>
                  <div className="auth-row-between">
                    <strong>{exported.package_name}.ringflow</strong>
                    <span>{exported.package_size_bytes} bytes</span>
                  </div>
                  <p>
                    SHA-256: <CodeText>{exported.package_checksum}</CodeText>
                  </p>
                  <div>
                    <Button size="sm" variant="primary" onClick={downloadExported}>
                      Download .ringflow File
                    </Button>
                  </div>
                </div>
              )}
            </CardBody>
          </Card>
        )}
      </div>

      <Modal
        open={tokenModalOpen}
        onClose={() => setTokenModalOpen(false)}
        title="Local API Token (Session Only)"
      >
        <div style={{ display: 'grid', gap: '1rem' }}>
          <Text variant="muted">
            Provide <CodeText>X-RingCraft-Token</CodeText> to export, import, or install
            packages locally.
          </Text>
          <Input
            label="X-RingCraft-Token"
            type="password"
            value={tokenDraft}
            onChange={(e) => setTokenDraft(e.target.value)}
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
                notify({ title: 'Local token updated', tone: 'ok' });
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
