import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import type { AuditLogItem } from '../../api/dashboard';
import {
  approveExecutionPlan,
  cancelWorkflowRun,
  clarifyExecutionPlan,
  decideRunApproval,
  generateExecutionPlan,
  getWorkflowRun,
  getWorkflowRunLogs,
  getWorkflowRunReport,
  previewExecutionPlan,
  recordPlanConsent,
  replanExecutionPlan,
  rollbackWorkflowRun,
  startWorkflowRun,
  verifyWorkflowRun,
} from '../../api/workflows';
import type {
  DryRunPreviewResponse,
  EnvironmentBindingRead,
  ExecutionReportResponse,
  PermissionConsentDecision,
  PlanGenerateResponse,
  RunVerificationResponse,
  WorkflowRunDetailResponse,
} from '../../api/workflows';
import AgentPipelineView from '../../components/agents/AgentPipelineView';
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
  CheckmarkDraw,
  CodeText,
  EmptyState,
  ErrorState,
  Heading,
  Input,
  Modal,
  Select,
  SkeletonCard,
  SkeletonHandoff,
  Tabs,
  Text,
  Textarea,
  useToast,
} from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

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

const EXAMPLE_GOALS = [
  'Read notes.txt in my workspace and create a structured summary.md',
  'Organize workspace files into docs, drafts, and archive folders',
  'Calculate SHA-256 checksums for files in the workspace and save checksums.txt',
  'Create a verified zip archive of the deliverables folder',
];

export default function AgentConsolePage({ onNavigate }: AgentConsolePageProps) {
  const {
    capabilities,
    localApiToken,
    setLocalApiToken,
    selectedLocalProfileId,
    setSelectedLocalProfileId,
  } = useAuth();
  const { notify } = useToast();

  const [mode, setMode] = useState<'initiate' | 'history'>('initiate');
  const [profileId, setProfileId] = useState(selectedLocalProfileId);
  const [planId, setPlanId] = useState(() => {
    try {
      return sessionStorage.getItem('ringcraft:selected_plan_id') || '';
    } catch {
      return '';
    }
  });
  const [plansRefreshKey, setPlansRefreshKey] = useState(0);
  const [profileBindings, setProfileBindings] = useState<EnvironmentBindingRead[]>([]);
  const [tokenModalOpen, setTokenModalOpen] = useState(false);
  const [tokenDraft, setTokenDraft] = useState(localApiToken);

  const [goalText, setGoalText] = useState('');
  const [goalTouched, setGoalTouched] = useState(false);
  const [generateState, setGenerateState] = useState<ButtonAsyncState>('idle');
  const [generateError, setGenerateError] = useState<string | null>(null);
  const [generateResult, setGenerateResult] = useState<PlanGenerateResponse | null>(null);
  const [clarificationAnswers, setClarificationAnswers] = useState<Record<string, string>>({});
  const [clarifyState, setClarifyState] = useState<ButtonAsyncState>('idle');
  const [clarifyError, setClarifyError] = useState<string | null>(null);
  const [replanStrategy, setReplanStrategy] = useState<'adapt_destination' | 'rescan_bindings'>('adapt_destination');
  const [replanState, setReplanState] = useState<ButtonAsyncState>('idle');
  const [replanError, setReplanError] = useState<string | null>(null);
  const [replanAttempt, setReplanAttempt] = useState(1);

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

  const trimmedGoal = goalText.trim();
  const goalValidationError =
    goalTouched && trimmedGoal.length < 3
      ? 'Describe your goal in at least 3 characters.'
      : trimmedGoal.length > 2000
        ? 'Goal cannot exceed 2000 characters.'
        : undefined;

  const handleGeneratePlan = async (e: FormEvent) => {
    e.preventDefault();
    setGoalTouched(true);
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }
    if (!profileId.trim()) {
      setGenerateError('Select a local profile before generating a plan.');
      return;
    }
    if (trimmedGoal.length < 3 || trimmedGoal.length > 2000) {
      return;
    }

    setGenerateState('loading');
    setGenerateError(null);
    setGenerateResult(null);
    setError(null);
    setRunDetail(null);
    setVerification(null);
    setReport(null);
    setLogs([]);

    try {
      const res = await generateExecutionPlan(localApiToken, {
        profile_id: profileId.trim(),
        goal: trimmedGoal,
      });
      setGenerateResult(res);

      if (res.status === 'clarification_required') {
        setGenerateState('idle');
        setClarificationAnswers({});
        setClarifyError(null);
        setClarifyState('idle');
        notify({
          title: 'Clarification required',
          description: res.clarification_requirements[0] || 'Check missing inputs in scan summary.',
          tone: 'ask',
        });
        return;
      }

      if (res.execution_plan_id) {
        setGenerateState('success');
        setPlanId(res.execution_plan_id);
        setPlansRefreshKey((prev) => prev + 1);
        notify({
          title: 'Execution plan generated',
          description: `${res.step_count} step(s) ready for dry-run review.`,
          tone: 'ok',
        });
        await loadDryRun(profileId.trim(), res.execution_plan_id);
      } else {
        setGenerateState('error');
        setGenerateError('Plan generation completed without an execution_plan_id.');
      }
    } catch (err) {
      setGenerateState('error');
      setGenerateError(
        err instanceof Error ? err.message : 'Failed to generate execution plan.',
      );
    }
  };

  const handleSubmitClarifications = async (e: FormEvent) => {
    e.preventDefault();
    if (!localApiToken || !profileId.trim() || !generateResult) return;

    const unresolvedNames =
      generateResult.clarification_items && generateResult.clarification_items.length > 0
        ? generateResult.clarification_items.map((item) => item.input_name)
        : [
            ...generateResult.scan_summary.missing_inputs,
            ...generateResult.scan_summary.ambiguous_inputs,
          ];

    const missingSelection = unresolvedNames.find((name) => !clarificationAnswers[name]?.trim());
    if (missingSelection) {
      setClarifyError(`Select a discovered file for "${missingSelection}" before submitting.`);
      return;
    }

    setClarifyState('loading');
    setClarifyError(null);
    try {
      const res = await clarifyExecutionPlan(localApiToken, {
        profile_id: profileId.trim(),
        goal: trimmedGoal,
        required_inputs: unresolvedNames,
        clarifications: clarificationAnswers,
      });
      setGenerateResult(res);

      if (res.status === 'clarification_required') {
        setClarifyState('idle');
        notify({ title: 'Additional clarification needed', tone: 'ask' });
        return;
      }

      if (res.execution_plan_id) {
        setClarifyState('success');
        setPlanId(res.execution_plan_id);
        setPlansRefreshKey((prev) => prev + 1);
        notify({
          title: 'Clarifications resolved & plan generated',
          description: `${res.step_count} step(s) ready for dry-run review.`,
          tone: 'ok',
        });
        await loadDryRun(profileId.trim(), res.execution_plan_id);
      }
    } catch (err) {
      setClarifyState('error');
      setClarifyError(
        err instanceof Error ? err.message : 'Could not resolve clarifications.',
      );
    }
  };

  const handleReplan = async () => {
    if (!localApiToken || !profileId.trim() || !preview) return;
    setReplanState('loading');
    setReplanError(null);
    try {
      const res = await replanExecutionPlan(localApiToken, {
        profile_id: profileId.trim(),
        execution_plan_id: preview.execution_plan_id,
        resolution_strategy: replanStrategy,
        replan_attempt: replanAttempt,
      });
      if (res.status === 'clarification_required') {
        setGenerateResult(res);
        setReplanState('idle');
        notify({ title: 'Clarification required before replanning', tone: 'ask' });
        return;
      }
      if (res.execution_plan_id) {
        setReplanState('success');
        setReplanAttempt((prev) => prev + 1);
        setPlanId(res.execution_plan_id);
        setPlansRefreshKey((prev) => prev + 1);
        setRunDetail(null);
        setVerification(null);
        setReport(null);
        setLogs([]);
        notify({
          title: 'Replanned execution plan created',
          description: `Revision ${res.plan_revision ?? ''} requires fresh dry-run, consent, and approval.`,
          tone: 'ok',
        });
        await loadDryRun(profileId.trim(), res.execution_plan_id);
      }
    } catch (err) {
      setReplanState('error');
      setReplanError(err instanceof Error ? err.message : 'Replanning failed.');
    }
  };

  const handleInitiate = async (e: FormEvent) => {
    e.preventDefault();
    if (!localApiToken) {
      setTokenModalOpen(true);
      return;
    }
    if (!profileId.trim() || !planId.trim()) {
      setError('Select both a Local Profile and an Execution Plan.');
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
            <Card className="rc-goal-card">
              <CardHeader>
                <div className="auth-row-between">
                  <div>
                    <Text variant="eyebrow">Natural-Language Planner · Scan & Propose</Text>
                    <Heading as="h2" size="h4">
                      Generate Execution Plan from Goal
                    </Heading>
                  </div>
                  <div className="dash-row-actions">
                    <Badge tone={profileBindings.length > 0 ? 'ok' : 'ask'}>
                      {profileBindings.length > 0
                        ? `${profileBindings.length} Bound Environment${profileBindings.length === 1 ? '' : 's'}`
                        : 'No Bindings Yet'}
                    </Badge>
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
                </div>
              </CardHeader>
              <CardBody>
                <div style={{ display: 'grid', gap: '1.25rem' }}>
                  <ProfilePlanSelector
                    localToken={localApiToken}
                    profileId={profileId}
                    planId={planId}
                    plansRefreshKey={plansRefreshKey}
                    onBindingsLoaded={setProfileBindings}
                    onProfileChange={(next) => {
                      setProfileId(next);
                      setSelectedLocalProfileId(next);
                      setPreview(null);
                      setRunDetail(null);
                      setVerification(null);
                      setReport(null);
                      setLogs([]);
                      setGenerateResult(null);
                      setGenerateError(null);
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
                  />

                  {localApiToken && (
                    <form onSubmit={handleGeneratePlan} noValidate className="rc-goal-form">
                      <Textarea
                        label="What should RingCraft accomplish?"
                        placeholder="Describe your file workflow in plain English (e.g., Read notes.txt in workspace and write a summary.md)…"
                        rows={3}
                        value={goalText}
                        onChange={(e) => {
                          setGoalText(e.target.value);
                          if (!goalTouched) setGoalTouched(true);
                          if (generateState !== 'idle') setGenerateState('idle');
                        }}
                        onBlur={() => setGoalTouched(true)}
                        error={goalValidationError}
                        hint={`${trimmedGoal.length}/2000 characters · Generates a draft plan only — never executes without your explicit consent & approval.`}
                      />

                      <div className="rc-goal-examples" aria-label="Example goals">
                        <span className="ds-text--caption">Try an example:</span>
                        <div className="rc-example-chips">
                          {EXAMPLE_GOALS.map((example) => (
                            <button
                              key={example}
                              type="button"
                              className="rc-example-chip"
                              onClick={() => {
                                setGoalText(example);
                                setGoalTouched(true);
                                setGenerateError(null);
                                setGenerateState('idle');
                              }}
                            >
                              {example}
                            </button>
                          ))}
                        </div>
                      </div>

                      <div className="rc-goal-actions">
                        <Button
                          type="submit"
                          variant="primary"
                          asyncState={generateState}
                          loadingLabel="Scanning & Planning…"
                          disabled={!profileId || trimmedGoal.length < 3}
                        >
                          Generate Plan
                        </Button>
                        {planId && (
                          <Button
                            type="button"
                            variant="subtle"
                            onClick={handleInitiate}
                            asyncState={loading ? 'loading' : 'idle'}
                            loadingLabel="Loading…"
                          >
                            Load Selected Plan into Dry-Run
                          </Button>
                        )}
                      </div>
                    </form>
                  )}

                  {generateState === 'loading' && (
                    <div className="rc-plan-progress" role="status" aria-live="polite">
                      <SkeletonCard />
                      <Text variant="caption">
                        Scanning bound workspace directories (read-only) and proposing a policy-checked execution plan…
                      </Text>
                    </div>
                  )}

                  {generateError && (
                    <ErrorState title="Plan generation failed" message={generateError} />
                  )}

                  {generateResult?.status === 'clarification_required' && (() => {
                    const items =
                      generateResult.clarification_items && generateResult.clarification_items.length > 0
                        ? generateResult.clarification_items
                        : [
                            ...generateResult.scan_summary.missing_inputs,
                            ...generateResult.scan_summary.ambiguous_inputs,
                          ].map((name) => ({
                            input_name: name,
                            status: 'MISSING' as const,
                            evidence: '',
                            candidates: [],
                          }));
                    const fallbackPaths =
                      generateResult.scan_summary.discovered_files &&
                      generateResult.scan_summary.discovered_files.length > 0
                        ? generateResult.scan_summary.discovered_files
                        : generateResult.scan_summary.available_inputs;

                    return (
                      <form
                        className="rc-clarification-box"
                        role="region"
                        aria-label="Clarification required"
                        onSubmit={handleSubmitClarifications}
                      >
                        <div className="auth-row-between">
                          <Heading as="h3" size="h4">
                            Clarification Required Before Planning
                          </Heading>
                          <Badge tone="ask">Needs Input</Badge>
                        </div>
                        <Text variant="muted">{generateResult.scan_summary.summary}</Text>
                        {generateResult.clarification_requirements.length > 0 && (
                          <ul className="dash-item-list">
                            {generateResult.clarification_requirements.map((reqText) => (
                              <li key={reqText}>{reqText}</li>
                            ))}
                          </ul>
                        )}

                        {items.length > 0 && (
                          <div style={{ display: 'grid', gap: '0.85rem' }}>
                            {items.map((item) => {
                              const candidateOptions = item.candidates.map((c) => ({
                                value: `${c.binding_key}/${c.relative_path}`,
                                label: `${c.binding_key}/${c.relative_path} (${c.match_reason}, ${Math.round(c.confidence * 100)}%)`,
                              }));
                              const seen = new Set(candidateOptions.map((o) => o.value));
                              const inventoryOptions = fallbackPaths
                                .filter((p) => !seen.has(p))
                                .map((p) => ({ value: p, label: p }));
                              const allOptions = [...candidateOptions, ...inventoryOptions];

                              return (
                                <Select
                                  key={item.input_name}
                                  label={`Resolve "${item.input_name}" (${item.status})`}
                                  value={clarificationAnswers[item.input_name] ?? ''}
                                  onChange={(ev) => {
                                    const val = ev.target.value;
                                    setClarificationAnswers((prev) => ({
                                      ...prev,
                                      [item.input_name]: val,
                                    }));
                                    setClarifyError(null);
                                  }}
                                  hint={item.evidence || 'Choose a discovered file from your bound workspace.'}
                                >
                                  <option value="">
                                    {allOptions.length > 0
                                      ? 'Select discovered file…'
                                      : 'No discovered files available in bound workspace'}
                                  </option>
                                  {allOptions.map((opt) => (
                                    <option key={opt.value} value={opt.value}>
                                      {opt.label}
                                    </option>
                                  ))}
                                </Select>
                              );
                            })}
                          </div>
                        )}

                        {clarifyError && (
                          <ErrorState title="Clarification error" message={clarifyError} />
                        )}

                        <div className="rc-goal-actions">
                          <Button
                            type="submit"
                            variant="primary"
                            asyncState={clarifyState}
                            loadingLabel="Resolving & Planning…"
                            disabled={
                              items.length === 0 ||
                              (fallbackPaths.length === 0 &&
                                items.every((i) => i.candidates.length === 0))
                            }
                          >
                            Submit Clarifications & Generate Plan
                          </Button>
                        </div>
                      </form>
                    );
                  })()}

                  {generateResult?.status === 'planned' && generateResult.execution_plan_id && (
                    <div className="rc-plan-success-box" role="status">
                      <CheckmarkDraw size={24} />
                      <div style={{ flex: 1 }}>
                        <div className="auth-row-between">
                          <Text variant="body">
                            <strong>Plan generated</strong> · <CodeText>{generateResult.execution_plan_id}</CodeText>
                          </Text>
                          <Badge tone="ok">{generateResult.plan_status ?? 'DRAFT'}</Badge>
                        </div>
                        <Text variant="caption">
                          {generateResult.scan_summary.summary} · {generateResult.step_count} step(s) loaded into Dry-Run below.
                        </Text>
                      </div>
                    </div>
                  )}
                </div>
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
              {preview && (preview.environment_changed || preview.blocked_actions.length > 0) && (
                <Card>
                  <CardHeader>
                    <div className="auth-row-between">
                      <Heading as="h3" size="h4">
                        Environment Collision or Blocked Step Detected
                      </Heading>
                      <Badge tone="ask">Replan Available</Badge>
                    </div>
                  </CardHeader>
                  <CardBody>
                    <div style={{ display: 'grid', gap: '0.85rem' }}>
                      <Text variant="muted">
                        {preview.environment_changed
                          ? 'Bound workspace files changed since this plan was created.'
                          : `Blocked step(s): ${preview.blocked_actions.join(', ')}`}
                      </Text>
                      <Select
                        label="Resolution Strategy"
                        value={replanStrategy}
                        onChange={(e) =>
                          setReplanStrategy(
                            e.target.value as 'adapt_destination' | 'rescan_bindings',
                          )
                        }
                        hint="Creates a new DRAFT revision; fresh dry-run, consent, and exact-hash approval are still required."
                      >
                        <option value="adapt_destination">
                          Adapt destination filenames safely (avoid overwrites)
                        </option>
                        <option value="rescan_bindings">
                          Re-scan declared bindings and replan
                        </option>
                      </Select>
                      {replanError && (
                        <ErrorState title="Replanning failed" message={replanError} />
                      )}
                      <div className="rc-goal-actions">
                        <Button
                          variant="primary"
                          asyncState={replanState}
                          loadingLabel="Replanning…"
                          onClick={handleReplan}
                        >
                          Replan Execution
                        </Button>
                      </div>
                    </div>
                  </CardBody>
                </Card>
              )}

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
