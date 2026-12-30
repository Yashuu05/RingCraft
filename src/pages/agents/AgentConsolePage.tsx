import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import type { AuditLogItem } from '../../api/dashboard';
import {
  approveExecutionPlan,
  cancelWorkflowRun,
  decideRunApproval,
  getWorkflowRun,
  getWorkflowRunLogs,
  getWorkflowRunReport,
  previewExecutionPlan,
  recordPlanConsent,
  rollbackWorkflowRun,
  startWorkflowRun,
  verifyWorkflowRun,
} from '../../api/workflows';
import type {
  DryRunPreviewResponse,
  ExecutionReportResponse,
  PermissionConsentDecision,
  RunVerificationResponse,
  WorkflowRunDetailResponse,
} from '../../api/workflows';
import AgentPipelineView from '../../components/agents/AgentPipelineView';
import AppShell from '../../components/shell/AppShell';
import BilingualReportViewer from '../../components/workflows/BilingualReportViewer';
import DryRunConsentCard from '../../components/workflows/DryRunConsentCard';
import ExecutionTimeline from '../../components/workflows/ExecutionTimeline';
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
  SkeletonCard,
  SkeletonHandoff,
  Tabs,
  Text,
  useToast,
} from '../../design-system';

interface AgentConsolePageProps {
  onNavigate: (to: string) => void;
}

interface SessionRunRecord {
  run_id: string;
  profile_id: string;
  status: string;
  started_at: string | null;
}

const POLL_STATUSES = new Set(['PENDING', 'RUNNING']);

export default function AgentConsolePage({ onNavigate }: AgentConsolePageProps) {
  const { capabilities, localApiToken, setLocalApiToken } = useAuth();
  const { notify } = useToast();

  const [mode, setMode] = useState<'initiate' | 'history'>('initiate');
  const [profileId, setProfileId] = useState('');
  const [planId, setPlanId] = useState('');
  const [tokenModalOpen, setTokenModalOpen] = useState(false);
  const [tokenDraft, setTokenDraft] = useState(localApiToken);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<DryRunPreviewResponse | null>(null);
  const [runDetail, setRunDetail] = useState<WorkflowRunDetailResponse | null>(null);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [verification, setVerification] = useState<RunVerificationResponse | null>(null);
  const [report, setReport] = useState<ExecutionReportResponse | null>(null);
  const [sessionRuns, setSessionRuns] = useState<SessionRunRecord[]>([]);

  const pollRef = useRef<number | null>(null);
  const localAvailable = capabilities?.capabilities?.workflow_execution === 'available';

  const recordSessionRun = useCallback((detail: WorkflowRunDetailResponse) => {
    setSessionRuns((prev) => {
      const next: SessionRunRecord = {
        run_id: detail.run_id,
        profile_id: detail.profile_id,
        status: detail.status,
        started_at: detail.started_at,
      };
      const filtered = prev.filter((r) => r.run_id !== detail.run_id);
      return [next, ...filtered];
    });
  }, []);

  // Live polling for active runs + audit logs
  useEffect(() => {
    if (!runDetail || !localApiToken || !POLL_STATUSES.has(runDetail.status)) {
      return;
    }

    const controller = new AbortController();
    pollRef.current = window.setTimeout(async () => {
      try {
        const [updated, latestLogs] = await Promise.all([
          getWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id, controller.signal),
          getWorkflowRunLogs(localApiToken, runDetail.run_id, runDetail.profile_id, 50, 0),
        ]);
        if (controller.signal.aborted) return;
        setRunDetail(updated);
        setLogs(latestLogs);
        recordSessionRun(updated);
      } catch {
        // Ignore aborted or transient poll errors
      }
    }, 1500);

    return () => {
      controller.abort();
      if (pollRef.current !== null) window.clearTimeout(pollRef.current);
    };
  }, [runDetail, localApiToken, recordSessionRun]);

  const loadDryRun = async (pId: string, epId: string) => {
    setLoading(true);
    setError(null);
    try {
      const res = await previewExecutionPlan(localApiToken, pId, epId);
      setPreview(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load dry-run preview.');
    } finally {
      setLoading(false);
    }
  };

  const handleInitiate = async (e: FormEvent) => {
    e.preventDefault();
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }
    if (!profileId.trim() || !planId.trim()) {
      setError('Both Local Profile ID and Execution Plan ID are required.');
      return;
    }
    setRunDetail(null);
    setVerification(null);
    setReport(null);
    setLogs([]);
    await loadDryRun(profileId.trim(), planId.trim());
  };

  const handleConsent = async (decisions: PermissionConsentDecision[]) => {
    if (!preview || !localApiToken) return;
    await recordPlanConsent(localApiToken, {
      profile_id: profileId.trim(),
      execution_plan_id: preview.execution_plan_id,
      expected_plan_hash: preview.plan_hash,
      decisions,
    });
    notify({ title: 'Consent recorded', tone: 'ok' });
    await loadDryRun(profileId.trim(), preview.execution_plan_id);
  };

  const handleApprove = async () => {
    if (!preview || !localApiToken) return;
    await approveExecutionPlan(localApiToken, {
      profile_id: profileId.trim(),
      execution_plan_id: preview.execution_plan_id,
      expected_plan_hash: preview.plan_hash,
    });
    notify({ title: 'Plan approved', tone: 'ok' });
    await loadDryRun(profileId.trim(), preview.execution_plan_id);
  };

  const handleStartRun = async () => {
    if (!preview || !localApiToken) return;
    const detail = await startWorkflowRun(localApiToken, {
      profile_id: profileId.trim(),
      execution_plan_id: preview.execution_plan_id,
      expected_plan_hash: preview.plan_hash,
      idempotency_key: `agent-${preview.execution_plan_id}-${Date.now()}`,
    });
    setRunDetail(detail);
    recordSessionRun(detail);
    const initialLogs = await getWorkflowRunLogs(
      localApiToken,
      detail.run_id,
      detail.profile_id,
      50,
      0,
    );
    setLogs(initialLogs);
    notify({ title: `Execution ${detail.status}`, tone: 'info' });
  };

  const handleDecideApproval = async (
    approvalId: string,
    decision: 'APPROVED' | 'REJECTED',
    reason: string,
  ) => {
    if (!runDetail || !localApiToken) return;
    const updated = await decideRunApproval(localApiToken, runDetail.run_id, approvalId, {
      profile_id: runDetail.profile_id,
      decision,
      decision_reason: reason,
    });
    setRunDetail(updated);
    recordSessionRun(updated);
    const latestLogs = await getWorkflowRunLogs(
      localApiToken,
      updated.run_id,
      updated.profile_id,
      50,
      0,
    );
    setLogs(latestLogs);
    notify({ title: `Approval ${decision.toLowerCase()}`, tone: decision === 'APPROVED' ? 'ok' : 'ask' });
  };

  // Optimistic UI for cancellation with rollback on failure
  const handleCancelRun = async () => {
    if (!runDetail || !localApiToken) return;
    const previous = runDetail;
    setRunDetail({ ...previous, status: 'CANCELLATION_REQUESTED' });
    try {
      const updated = await cancelWorkflowRun(localApiToken, previous.run_id, previous.profile_id);
      setRunDetail(updated);
      recordSessionRun(updated);
      notify({ title: 'Run cancelled', tone: 'ask' });
    } catch (err) {
      setRunDetail(previous);
      notify({
        title: 'Cancel failed',
        description: err instanceof Error ? err.message : 'Reverted optimistic status.',
        tone: 'stop',
      });
    }
  };

  const handleRollback = async () => {
    if (!runDetail || !localApiToken) return;
    const res = await rollbackWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id);
    const updated = await getWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id);
    setRunDetail(updated);
    recordSessionRun(updated);
    notify({
      title: `Rollback ${res.status}`,
      description: `${res.reverted_count} reverted, ${res.failed_count} failed`,
      tone: res.failed_count > 0 ? 'ask' : 'ok',
    });
  };

  const handleVerify = async () => {
    if (!runDetail || !localApiToken) return;
    const [verRes, repRes, logRes] = await Promise.all([
      verifyWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id),
      getWorkflowRunReport(localApiToken, runDetail.run_id, runDetail.profile_id),
      getWorkflowRunLogs(localApiToken, runDetail.run_id, runDetail.profile_id, 50, 0),
    ]);
    setVerification(verRes);
    setReport(repRes);
    setLogs(logRes);
    notify({ title: 'Verification & bilingual report ready', tone: 'ok' });
  };

  const openSessionRun = async (record: SessionRunRecord) => {
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [detail, runLogs] = await Promise.all([
        getWorkflowRun(localApiToken, record.run_id, record.profile_id),
        getWorkflowRunLogs(localApiToken, record.run_id, record.profile_id, 50, 0),
      ]);
      setRunDetail(detail);
      setLogs(runLogs);
      setMode('initiate');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load run.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <AppShell
      currentPath="/agents"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Agent Console' }]}
      onNavigate={onNavigate}
    >
      <div className="dash-stack">
        <div className="auth-row-between">
          <div>
            <Text variant="eyebrow">Agentic Orchestration</Text>
            <Heading as="h1" size="h2">
              Agent Execution Console
            </Heading>
            <Text variant="lead">
              Follow how RingCraft validates permissions, pauses for human approval, verifies
              outputs, and writes plain-language English and Hindi reports.
            </Text>
          </div>
          <Tabs
            ariaLabel="Agent console view"
            value={mode}
            onChange={setMode}
            items={[
              { id: 'initiate', label: 'Live Console' },
              { id: 'history', label: `Session History (${sessionRuns.length})` },
            ]}
          />
        </div>

        <Card>
          <CardBody>
            <AgentPipelineView
              preview={preview}
              run={runDetail}
              verified={Boolean(verification?.overall_verified)}
            />
          </CardBody>
        </Card>

        {!localAvailable ? (
          <EmptyState
            title="Local agent execution is disabled in CLOUD mode"
            description="Start the backend with APP_MODE=LOCAL to run guarded tools, HITL approvals, and verification."
          />
        ) : mode === 'history' ? (
          <Card>
            <CardHeader>
              <Heading as="h2" size="h4">
                Session Execution History
              </Heading>
            </CardHeader>
            <CardBody>
              {sessionRuns.length > 0 ? (
                <ul className="dash-item-list">
                  {sessionRuns.map((item) => (
                    <li key={item.run_id}>
                      <div>
                        <CodeText>{item.run_id}</CodeText>
                        <p className="ds-text--muted">Profile: {item.profile_id}</p>
                      </div>
                      <div className="dash-row-actions">
                        <Badge tone={item.status === 'COMPLETED' ? 'ok' : 'info'}>
                          {item.status}
                        </Badge>
                        <Button size="sm" variant="subtle" onClick={() => openSessionRun(item)}>
                          Open
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <EmptyState
                  title="No runs in this session yet"
                  description="Initiate a plan dry-run and execution in the Live Console tab to track it here."
                />
              )}
            </CardBody>
          </Card>
        ) : (
          <>
            <Card>
              <CardHeader>
                <div className="auth-row-between">
                  <Heading as="h2" size="h4">
                    Initiate Plan Verification & Execution
                  </Heading>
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
                </div>
              </CardHeader>
              <CardBody>
                <form className="dash-inline-form" onSubmit={handleInitiate}>
                  <Input
                    label="Local Profile ID"
                    placeholder="UserProfile UUID"
                    value={profileId}
                    onChange={(e) => setProfileId(e.target.value)}
                    required
                  />
                  <Input
                    label="Execution Plan ID"
                    placeholder="ExecutionPlan UUID"
                    value={planId}
                    onChange={(e) => setPlanId(e.target.value)}
                    required
                  />
                  <Button
                    type="submit"
                    variant="primary"
                    asyncState={loading ? 'loading' : 'idle'}
                    loadingLabel="Loading…"
                  >
                    Load Plan
                  </Button>
                </form>
              </CardBody>
            </Card>

            {error && (
              <ErrorState
                title="Agent console error"
                message={error}
                action={
                  profileId && planId ? (
                    <Button
                      size="sm"
                      variant="primary"
                      onClick={() => loadDryRun(profileId.trim(), planId.trim())}
                    >
                      Retry
                    </Button>
                  ) : undefined
                }
              />
            )}

            <SkeletonHandoff
              loading={loading}
              minHeight={preview ? '180px' : undefined}
              skeleton={<SkeletonCard />}
            >
              {preview && (
                <DryRunConsentCard
                  preview={preview}
                  onConsent={handleConsent}
                  onApprove={handleApprove}
                  onStartRun={handleStartRun}
                />
              )}
            </SkeletonHandoff>

            {runDetail && (
              <ExecutionTimeline
                run={runDetail}
                onDecideApproval={handleDecideApproval}
                onCancel={handleCancelRun}
                onRollback={handleRollback}
                onVerify={handleVerify}
              />
            )}

            <BilingualReportViewer
              verification={verification}
              report={report}
              logs={logs}
            />
          </>
        )}
      </div>

      <Modal
        open={tokenModalOpen}
        onClose={() => setTokenModalOpen(false)}
        title="Local API Token (Session Only)"
      >
        <div style={{ display: 'grid', gap: '1rem' }}>
          <Text variant="muted">
            Provide <CodeText>X-RingCraft-Token</CodeText> to communicate with local agent
            execution routes.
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
