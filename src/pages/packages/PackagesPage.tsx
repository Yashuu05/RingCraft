import { useState } from 'react';
import type { ChangeEvent, FormEvent } from 'react';
import {
  exportRingflowPackage,
  importRingflowPackage,
  installRingflowWorkflow,
} from '../../api/workflows';
import type {
  PackageExportResponse,
  PackageImportResponse,
  PackageInstallResponse,
} from '../../api/workflows';
import { PackageFileIcon, ShieldCheckIcon } from '../../components/Icons';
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
  Input,
  Text,
  useToast,
} from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface PackagesPageProps {
  onNavigate: (to: string) => void;
}

export default function PackagesPage({ onNavigate }: PackagesPageProps) {
  const { localApiToken, setLocalApiToken } = useAuth();
  const { notify } = useToast();

  const [tokenInput, setTokenInput] = useState(localApiToken);
  const [profileId, setProfileId] = useState('');
  const [versionId, setVersionId] = useState('');
  const [packageName, setPackageName] = useState('');
  const [packageB64, setPackageB64] = useState('');

  const [exportState, setExportState] = useState<ButtonAsyncState>('idle');
  const [importState, setImportState] = useState<ButtonAsyncState>('idle');
  const [installState, setInstallState] = useState<ButtonAsyncState>('idle');

  const [exported, setExported] = useState<PackageExportResponse | null>(null);
  const [imported, setImported] = useState<PackageImportResponse | null>(null);
  const [installed, setInstalled] = useState<PackageInstallResponse | null>(null);

  const activeToken = tokenInput.trim() || localApiToken;

  const handleSaveToken = () => {
    setLocalApiToken(tokenInput.trim());
    notify({ tone: 'ok', title: 'Local runtime token updated for this session' });
  };

  const handleExport = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeToken || !profileId.trim() || !versionId.trim()) {
      notify({ tone: 'ask', title: 'Provide local token, profile ID, and workflow version ID' });
      return;
    }
    setExportState('loading');
    try {
      const res = await exportRingflowPackage(activeToken, {
        profile_id: profileId.trim(),
        workflow_version_id: versionId.trim(),
        package_name: packageName.trim() || undefined,
      });
      setExported(res);
      setPackageB64(res.package_base64);
      setExportState('success');
      notify({ tone: 'ok', title: `Exported ${res.package_name}.ringflow` });
    } catch (err) {
      setExportState('error');
      notify({
        tone: 'stop',
        title: 'Export failed',
        description: err instanceof Error ? err.message : 'Could not export package.',
      });
    }
  };

  const handleDownload = () => {
    if (!exported) return;
    const raw = atob(exported.package_base64);
    const bytes = new Uint8Array(raw.length);
    for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i);
    const blob = new Blob([bytes], { type: 'application/zip' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${exported.package_name}.ringflow`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleFileSelect = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const buf = reader.result;
      if (buf instanceof ArrayBuffer) {
        const bytes = new Uint8Array(buf);
        let bin = '';
        for (let i = 0; i < bytes.length; i += 1) bin += String.fromCharCode(bytes[i]);
        setPackageB64(btoa(bin));
        notify({ tone: 'ok', title: `Loaded ${file.name}` });
      }
    };
    reader.readAsArrayBuffer(file);
  };

  const handleImport = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeToken || !profileId.trim() || !packageB64.trim()) {
      notify({ tone: 'ask', title: 'Provide local token, target profile ID, and .ringflow payload' });
      return;
    }
    setImportState('loading');
    try {
      const res = await importRingflowPackage(activeToken, {
        profile_id: profileId.trim(),
        package_base64: packageB64.trim(),
      });
      setImported(res);
      setVersionId(res.workflow_version_id);
      setImportState('success');
      notify({ tone: 'ok', title: `Imported ${res.workflow_name} (0 inherited grants)` });
    } catch (err) {
      setImportState('error');
      notify({
        tone: 'stop',
        title: 'Import rejected',
        description: err instanceof Error ? err.message : 'Package failed validation.',
      });
    }
  };

  const handleInstall = async () => {
    if (!activeToken || !profileId.trim() || !versionId.trim()) return;
    setInstallState('loading');
    try {
      const res = await installRingflowWorkflow(activeToken, {
        profile_id: profileId.trim(),
        workflow_version_id: versionId.trim(),
      });
      setInstalled(res);
      setInstallState('success');
      notify({
        tone: res.status === 'planned' ? 'ok' : 'ask',
        title: `Install status: ${res.status}`,
      });
    } catch (err) {
      setInstallState('error');
      notify({
        tone: 'stop',
        title: 'Install failed',
        description: err instanceof Error ? err.message : 'Could not install workflow.',
      });
    }
  };

  return (
    <AppShell
      currentPath="/packages"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Packages (.ringflow)' }]}
      onNavigate={onNavigate}
    >
      <div style={{ display: 'grid', gap: '1.25rem' }}>
        <div className="auth-row-between">
          <div>
            <Text variant="eyebrow">Portable Bundles</Text>
            <Heading as="h1" size="h2">
              .ringflow Packages
            </Heading>
            <Text variant="muted">
              Export signed-checksum bundles without local paths or secrets, import into any profile with zero inherited grants, and adapt to local bindings.
            </Text>
          </div>
          <Badge tone="ok" dot>
            Zero Inherited Permissions
          </Badge>
        </div>

        <Card>
          <CardBody>
            <div className="dash-create-bar">
              <Input
                label="Local API Token (X-RingCraft-Token)"
                type="password"
                value={tokenInput}
                onChange={(e) => setTokenInput(e.target.value)}
                placeholder="Paste local runtime token"
              />
              <Input
                label="Target / Owner Profile ID"
                value={profileId}
                onChange={(e) => setProfileId(e.target.value)}
                placeholder="UUID of local UserProfile"
              />
              <Button variant="subtle" onClick={handleSaveToken}>
                Set Session Token
              </Button>
            </div>
          </CardBody>
        </Card>

        <div className="dash-two-col">
          <Card variant="elevated">
            <CardHeader>
              <Heading as="h2" size="h4">
                Export .ringflow Bundle
              </Heading>
              <Text variant="muted">Strips absolute paths, tokens, logs, and local permission grants.</Text>
            </CardHeader>
            <CardBody>
              <form onSubmit={handleExport} style={{ display: 'grid', gap: '0.9rem' }}>
                <Input
                  label="Workflow Version ID"
                  value={versionId}
                  onChange={(e) => setVersionId(e.target.value)}
                  placeholder="UUID of WorkflowVersion"
                  required
                />
                <Input
                  label="Package Name (optional)"
                  value={packageName}
                  onChange={(e) => setPackageName(e.target.value)}
                  placeholder="e.g. submission_organiser"
                />
                <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
                  <Button type="submit" variant="primary" asyncState={exportState} loadingLabel="Exporting…">
                    <PackageFileIcon /> Export .ringflow
                  </Button>
                  {exported && (
                    <Button type="button" variant="ghost" onClick={handleDownload}>
                      Download ({exported.package_size_bytes} B)
                    </Button>
                  )}
                </div>
                {exported && (
                  <div className="mono-chip">
                    SHA-256: {exported.package_checksum.slice(0, 24)}…
                  </div>
                )}
              </form>
            </CardBody>
          </Card>

          <Card variant="elevated">
            <CardHeader>
              <Heading as="h2" size="h4">
                Import & Install .ringflow
              </Heading>
              <Text variant="muted">Validates ZIP entries, schema 1.0.0, SHA-256 checksum, and 14-tool registry.</Text>
            </CardHeader>
            <CardBody>
              <form onSubmit={handleImport} style={{ display: 'grid', gap: '0.9rem' }}>
                <label className="ds-field">
                  <span className="ds-label">Load .ringflow file</span>
                  <input type="file" accept=".ringflow,.zip" onChange={handleFileSelect} />
                </label>
                <Input
                  label="Or paste package base64"
                  value={packageB64}
                  onChange={(e) => setPackageB64(e.target.value)}
                  placeholder="UEsDBBQAAAAI..."
                />
                <div style={{ display: 'flex', gap: '0.6rem', flexWrap: 'wrap' }}>
                  <Button type="submit" variant="primary" asyncState={importState} loadingLabel="Validating…">
                    <ShieldCheckIcon /> Validate & Import
                  </Button>
                  <Button
                    type="button"
                    variant="subtle"
                    disabled={!versionId.trim()}
                    asyncState={installState}
                    loadingLabel="Installing…"
                    onClick={handleInstall}
                  >
                    Install for Profile
                  </Button>
                </div>

                {imported && (
                  <div style={{ display: 'grid', gap: '0.4rem' }}>
                    <Badge tone="ok" dot>
                      Imported: {imported.workflow_name} ({imported.inherited_permissions_count} inherited grants)
                    </Badge>
                    <CodeText>version_id: {imported.workflow_version_id}</CodeText>
                  </div>
                )}

                {installed && (
                  <div style={{ display: 'grid', gap: '0.4rem' }}>
                    <Badge tone={installed.status === 'planned' ? 'ok' : 'ask'} dot>
                      Install: {installed.status}
                    </Badge>
                    {installed.execution_plan_id && (
                      <CodeText>plan_id: {installed.execution_plan_id}</CodeText>
                    )}
                    {installed.clarification_requirements.map((msg) => (
                      <Text key={msg} variant="muted">
                        • {msg}
                      </Text>
                    ))}
                  </div>
                )}
              </form>
            </CardBody>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
