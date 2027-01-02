import { useEffect, useRef, useState } from 'react';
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
import AppShell from '../../components/shell/AppShell';
import BilingualReportViewer from '../../components/workflows/BilingualReportViewer';
import DryRunConsentCard from '../../components/workflows/DryRunConsentCard';
import ExecutionTimeline from '../../components/workflows/ExecutionTimeline';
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
  SkeletonCard,
  SkeletonHandoff,
  Text,
  useToast,
} from '../../design-system';

interface WorkflowsPageProps {
  onNavigate: (to: string) => void;
}

const POLLING_STATUSES = new Set(['PENDING', 'RUNNING']);

export default function WorkflowsPage({ onNavigate }: WorkflowsPageProps) {
  const {
    capabilities,
    localApiToken,
    setLocalApiToken,
    selectedLocalProfileId,
    setSelectedLocalProfileId,
  } = useAuth();
  const { notify } = useToast();

  const [profileId, setProfileId] = useState(selectedLocalProfileId);
  const [planId, setPlanId] = useState(() => {
    try {
      return sessionStorage.getItem('ringcraft:selected_plan_id') || '';
    } catch {
      return '';
    }
  });
  const [formErrors, setFormErrors] = useState<{ profileId?: string; planId?: string }>({});
  const [tokenModalOpen, setTokenModalOpen] = useState(false);
  const [tokenDraft, setTokenDraft] = useState(localApiToken);

  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const [preview, setPreview] = useState<DryRunPreviewResponse | null>(null);

  const [runDetail, setRunDetail] = useState<WorkflowRunDetailResponse | null>(null);
  const [verification, setVerification] = useState<RunVerificationResponse | null>(null);
  const [report, setReport] = useState<ExecutionReportResponse | null>(null);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const pollTimerRef = useRef<number | null>(null);

  const localAvailable = capabilities?.capabilities?.dry_run === 'available';

  useEffect(() => {
    if (selectedLocalProfileId && selectedLocalProfileId !== profileId) {
      setProfileId(selectedLocalProfileId);
    }
  }, [selectedLocalProfileId, profileId]);

  useEffect(() => {
    if (!localApiToken || !profileId) return;
    const params = new URLSearchParams(window.location.search);
    const qRunId = params.get('run_id');
    if (qRunId && (!runDetail || runDetail.run_id !== qRunId)) {
      getWorkflowRun(localApiToken, qRunId, profileId)
        .then((detail) => setRunDetail(detail))
        .catch(() => {
          // Ignore stale query run_id
        });
    }
  }, [localApiToken, profileId, runDetail]);

  useEffect(() => {
    if (!runDetail || !localApiToken || !POLLING_STATUSES.has(runDetail.status)) {
      return;
    }

    const controller = new AbortController();
    pollTimerRef.current = window.setTimeout(() => {
      getWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id, controller.signal)
        .then((updated) => {
          if (!controller.signal.aborted) setRunDetail(updated);
        })
        .catch(() => {
          // Ignore aborted polls
        });
    }, 1500);

    return () => {
      controller.abort();
      if (pollTimerRef.current !== null) window.clearTimeout(pollTimerRef.current);
    };
  }, [runDetail, localApiToken]);

  const validateIds = () => {
    const next: { profileId?: string; planId?: string } = {};
    if (!profileId.trim()) next.profileId = 'Enter a local UserProfile ID.';
    if (!planId.trim()) next.planId = 'Enter an ExecutionPlan ID.';
    setFormErrors(next);
    return Object.keys(next).length === 0;
  };

  const runDryPreview = async (pId: string, epId: string) => {
    setPreviewLoading(true);
    setPreviewError(null);
    try {
      const res = await previewExecutionPlan(localApiToken, pId, epId);
      setPreview(res);
    } catch (err) {
      setPreview(null);
      setPreviewError(err instanceof Error ? err.message : 'Dry-run preview failed.');
    } finally {
      setPreviewLoading(false);
    }
  };

  const handleLoadPreview = async (e: FormEvent) => {
    e.preventDefault();
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }
    if (!validateIds()) return;
    setRunDetail(null);
    setVerification(null);
    setReport(null);
    setLogs([]);
    await runDryPreview(profileId.trim(), planId.trim());
  };

  const handleConsent = async (decisions: PermissionConsentDecision[]) => {
    if (!preview || !localApiToken) return;
    try {
      await recordPlanConsent(localApiToken, {
        profile_id: profileId.trim(),
        execution_plan_id: preview.execution_plan_id,
        expected_plan_hash: preview.plan_hash,
        decisions,
      });
      notify({ title: 'Permission consent recorded', tone: 'ok' });
      await runDryPreview(profileId.trim(), preview.execution_plan_id);
    } catch (err) {
      notify({
        title: 'Consent failed',
        description: err instanceof Error ? err.message : 'Try again.',
        tone: 'stop',
      });
      throw err;
    }
  };

  const handleApprove = async () => {
    if (!preview || !localApiToken) return;
    try {
      await approveExecutionPlan(localApiToken, {
        profile_id: profileId.trim(),
        execution_plan_id: preview.execution_plan_id,
        expected_plan_hash: preview.plan_hash,
      });
      notify({ title: 'Execution plan approved', tone: 'ok' });
      await runDryPreview(profileId.trim(), preview.execution_plan_id);
    } catch (err) {
      notify({
        title: 'Approval failed',
        description: err instanceof Error ? err.message : 'Try again.',
        tone: 'stop',
      });
      throw err;
    }
  };

  const handleStartRun = async () => {
    if (!preview || !localApiToken) return;
    const idempotencyKey = `ui-${preview.execution_plan_id}-${Date.now()}`;
    try {
      const detail = await startWorkflowRun(localApiToken, {
        profile_id: profileId.trim(),
        execution_plan_id: preview.execution_plan_id,
        expected_plan_hash: preview.plan_hash,
        idempotency_key: idempotencyKey,
      });
      setRunDetail(detail);
      setVerification(null);
      setReport(null);
      setLogs([]);
      notify({ title: `Run ${detail.status}`, tone: 'info' });
    } catch (err) {
      notify({
        title: 'Could not start run',
        description: err instanceof Error ? err.message : 'Try again.',
        tone: 'stop',
      });
      throw err;
    }
  };

  const handleDecideApproval = async (
    approvalId: string,
    decision: 'APPROVED' | 'REJECTED',
    reason: string,
  ) => {
    if (!runDetail || !localApiToken) return;
    try {
      const updated = await decideRunApproval(localApiToken, runDetail.run_id, approvalId, {
        profile_id: runDetail.profile_id,
        decision,
        decision_reason: reason,
      });
      setRunDetail(updated);
      notify({ title: `Action ${decision.toLowerCase()}`, tone: decision === 'APPROVED' ? 'ok' : 'ask' });
    } catch (err) {
      notify({
        title: 'Decision failed',
        description: err instanceof Error ? err.message : 'Try again.',
        tone: 'stop',
      });
    }
  };

  const handleCancelRun = async () => {
    if (!runDetail || !localApiToken) return;
    const updated = await cancelWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id);
    setRunDetail(updated);
    notify({ title: 'Run cancelled', tone: 'ask' });
  };

  const handleRollbackRun = async () => {
    if (!runDetail || !localApiToken) return;
    const res = await rollbackWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id);
    const updated = await getWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id);
    setRunDetail(updated);
    notify({
      title: `Rollback ${res.status}`,
      description: `Reverted: ${res.reverted_count}, Failed: ${res.failed_count}`,
      tone: res.failed_count > 0 ? 'ask' : 'ok',
    });
  };

  const handleVerifyAndReport = async () => {
    if (!runDetail || !localApiToken) return;
    const [verRes, repRes, logRes] = await Promise.all([
      verifyWorkflowRun(localApiToken, runDetail.run_id, runDetail.profile_id),
      getWorkflowRunReport(localApiToken, runDetail.run_id, runDetail.profile_id),
      getWorkflowRunLogs(localApiToken, runDetail.run_id, runDetail.profile_id, 50, 0),
    ]);
    setVerification(verRes);
    setReport(repRes);
    setLogs(logRes);
    notify({ title: 'Verification & bilingual report loaded', tone: 'ok' });
  };

  return (
    <AppShell
      currentPath="/workflows"
      breadcrumbs={[{ label: 'RingCraft', href: '/workspace' }, { label: 'Workflows' }]}
      onNavigate={onNavigate}
    >
      <div className="dash-stack">
        <div className="auth-row-between">
          <div>
            <Text variant="eyebrow">Dry-Run · HITL · Verification</Text>
            <Heading as="h1" size="h2">
              Controlled Workflow Execution
            </Heading>
            <Text variant="lead">
              Preview an execution plan, grant explicit permissions, approve exact hashes, and
              monitor live execution with human-in-the-loop checkpoints and rollback.
            </Text>
          </div>
          <Badge tone={localAvailable ? 'ok' : 'ask'}>
            {localAvailable ? 'Local Execution Ready' : 'CLOUD Mode (Execution Disabled)'}
          </Badge>
        </div>

        {!localAvailable ? (
          <EmptyState
            title="Local execution is disabled in CLOUD mode"
            description="Dry-run preview, controlled execution, HITL approvals, and rollback run only on the local FastAPI backend (APP_MODE=LOCAL)."
          />
        ) : (
          <>
            <Card>
              <CardHeader>
                <div className="auth-row-between">
                  <Heading as="h2" size="h4">
                    Load Execution Plan for Dry-Run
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
                <form onSubmit={handleLoadPreview} noValidate style={{ display: 'grid', gap: '1rem' }}>
                  <ProfilePlanSelector
                    localToken={localApiToken}
                    profileId={profileId}
                    planId={planId}
                    onProfileChange={(next) => {
                      setProfileId(next);
                      setSelectedLocalProfileId(next);
                      setPreview(null);
                      setRunDetail(null);
                      setVerification(null);
                      setReport(null);
                      setLogs([]);
                    }}
                    onPlanChange={(next) => {
                      setPlanId(next);
                      try {
                        if (next) sessionStorage.setItem('ringcraft:selected_plan_id', next);
                      } catch {
                        // ignore
                      }
                    }}
                    onOpenTokenModal={() => {
                      setTokenDraft(localApiToken);
                      setTokenModalOpen(true);
                    }}
                    profileError={formErrors.profileId}
                    planError={formErrors.planId}
                  />
                  {localApiToken && (
                    <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                      <Button
                        type="submit"
                        variant="primary"
                        asyncState={previewLoading ? 'loading' : 'idle'}
                        loadingLabel="Running Dry-Run…"
                        disabled={!profileId || !planId}
                      >
                        Preview Plan
                      </Button>
                    </div>
                  )}
                </form>
              </CardBody>
            </Card>

            {previewError && (
              <ErrorState title="Dry-run preview error" message={previewError} />
            )}

            <SkeletonHandoff
              loading={previewLoading}
              minHeight={preview ? '200px' : undefined}
              skeleton={<SkeletonCard />}
            >
              {preview ? (
                <DryRunConsentCard
                  preview={preview}
                  onConsent={handleConsent}
                  onApprove={handleApprove}
                  onStartRun={handleStartRun}
                />
              ) : (
                !previewError && (
                  <EmptyState
                    title="No execution plan loaded"
                    description="Enter a local profile_id and execution_plan_id above to inspect affected paths, required permissions, and risk levels before running."
                  />
                )
              )}
            </SkeletonHandoff>

            {runDetail && (
              <ExecutionTimeline
                run={runDetail}
                onDecideApproval={handleDecideApproval}
                onCancel={handleCancelRun}
                onRollback={handleRollbackRun}
                onVerify={handleVerifyAndReport}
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
            Enter your local <CodeText>X-RingCraft-Token</CodeText> to run dry-runs, approvals,
            and execution on <CodeText>127.0.0.1:8000</CodeText>.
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
