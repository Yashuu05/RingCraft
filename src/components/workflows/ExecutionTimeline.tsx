import { useState } from 'react';
import type { WorkflowRunDetailResponse } from '../../api/workflows';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CodeText,
  Heading,
  Input,
  Modal,
  Text,
} from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface ExecutionTimelineProps {
  run: WorkflowRunDetailResponse;
  onDecideApproval: (
    approvalId: string,
    decision: 'APPROVED' | 'REJECTED',
    reason: string,
  ) => Promise<void>;
  onCancel: () => Promise<void>;
  onRollback: () => Promise<void>;
  onVerify: () => Promise<void>;
}

const ACTIVE_STATUSES = new Set(['PENDING', 'RUNNING', 'AWAITING_APPROVAL']);

export default function ExecutionTimeline({
  run,
  onDecideApproval,
  onCancel,
  onRollback,
  onVerify,
}: ExecutionTimelineProps) {
  const [reasonDraft, setReasonDraft] = useState('');
  const [busyApprovalId, setBusyApprovalId] = useState<string | null>(null);
  const [cancelState, setCancelState] = useState<ButtonAsyncState>('idle');
  const [rollbackState, setRollbackState] = useState<ButtonAsyncState>('idle');
  const [verifyState, setVerifyState] = useState<ButtonAsyncState>('idle');
  const [confirmRollbackOpen, setConfirmRollbackOpen] = useState(false);

  const isActive = ACTIVE_STATUSES.has(run.status);

  const handleDecision = async (
    approvalId: string,
    decision: 'APPROVED' | 'REJECTED',
  ) => {
    setBusyApprovalId(approvalId);
    try {
      await onDecideApproval(approvalId, decision, reasonDraft);
      setReasonDraft('');
    } finally {
      setBusyApprovalId(null);
    }
  };

  return (
    <>
      <Card variant="elevated">
        <CardHeader>
          <div className="auth-row-between">
            <div>
              <Text variant="eyebrow">Controlled Execution</Text>
              <Heading as="h2" size="h4">
                Run <CodeText>{run.run_id}</CodeText>
              </Heading>
            </div>
            <Badge
              tone={
                run.status === 'COMPLETED' || run.status === 'ROLLED_BACK'
                  ? 'ok'
                  : run.status === 'AWAITING_APPROVAL'
                    ? 'ask'
                    : run.status === 'FAILED'
                      ? 'stop'
                      : 'info'
              }
              dot
              pulse={isActive}
            >
              {run.status}
            </Badge>
          </div>
        </CardHeader>

        <CardBody>
          <div style={{ display: 'grid', gap: '1.25rem' }}>
            {run.failure_summary && (
              <div className="auth-notice auth-notice--warn" role="alert">
                <strong>{run.failure_code || 'Run Notice'}:</strong> {run.failure_summary}
              </div>
            )}

            {run.pending_approvals.length > 0 && (
              <div className="auth-notice auth-notice--warn" role="region" aria-label="Pending human approvals">
                <strong>Human-in-the-Loop Approval Required</strong>
                {run.pending_approvals.map((apr) => (
                  <div
                    key={apr.id}
                    style={{
                      padding: '0.85rem',
                      borderRadius: '8px',
                      background: 'var(--paper)',
                      border: '1px solid var(--line)',
                      display: 'grid',
                      gap: '0.75rem',
                    }}
                  >
                    <div className="auth-row-between">
                      <strong>{apr.action_type}</strong>
                      <CodeText>{apr.resource_reference}</CodeText>
                    </div>
                    <p className="ds-text--muted">{apr.reason_summary}</p>
                    <Input
                      label="Decision note (optional)"
                      value={reasonDraft}
                      onChange={(e) => setReasonDraft(e.target.value)}
                      placeholder="Reason for approving or rejecting"
                    />
                    <div style={{ display: 'flex', gap: '0.6rem' }}>
                      <Button
                        size="sm"
                        variant="primary"
                        asyncState={busyApprovalId === apr.id ? 'loading' : 'idle'}
                        loadingLabel="Submitting…"
                        onClick={() => handleDecision(apr.id, 'APPROVED')}
                      >
                        Approve & Resume
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        disabled={busyApprovalId === apr.id}
                        onClick={() => handleDecision(apr.id, 'REJECTED')}
                      >
                        Reject
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            <ul className="dash-item-list" aria-label="Step execution timeline">
              {run.steps.map((step) => (
                <li key={step.step_execution_id}>
                  <div>
                    <strong>
                      {step.sequence_number}. {step.action}
                    </strong>{' '}
                    <CodeText>{step.step_key}</CodeText>
                    {step.error_summary && (
                      <p className="ds-text--caption" style={{ color: 'var(--stop)' }}>
                        {step.error_code}: {step.error_summary}
                      </p>
                    )}
                  </div>
                  <div className="dash-row-actions">
                    <Badge tone="neutral">Attempt {step.attempt_number}</Badge>
                    <Badge
                      tone={
                        step.status === 'SUCCEEDED'
                          ? 'ok'
                          : step.status === 'AWAITING_APPROVAL'
                            ? 'ask'
                            : step.status === 'FAILED'
                              ? 'stop'
                              : 'info'
                      }
                    >
                      {step.status}
                    </Badge>
                  </div>
                </li>
              ))}
            </ul>

            <div className="auth-row-between">
              <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
                {isActive && (
                  <Button
                    size="sm"
                    variant="danger"
                    asyncState={cancelState}
                    loadingLabel="Cancelling…"
                    onClick={async () => {
                      setCancelState('loading');
                      try {
                        await onCancel();
                        setCancelState('success');
                      } catch {
                        setCancelState('error');
                      }
                    }}
                  >
                    Cancel Run
                  </Button>
                )}
                {!isActive && run.status !== 'ROLLED_BACK' && (
                  <Button
                    size="sm"
                    variant="ghost"
                    asyncState={rollbackState}
                    loadingLabel="Rolling back…"
                    successLabel="Rolled back"
                    onClick={() => setConfirmRollbackOpen(true)}
                  >
                    Rollback Mutations
                  </Button>
                )}
              </div>

              {!isActive && (
                <Button
                  size="sm"
                  variant="primary"
                  asyncState={verifyState}
                  loadingLabel="Verifying…"
                  successLabel="Verified"
                  onClick={async () => {
                    setVerifyState('loading');
                    try {
                      await onVerify();
                      setVerifyState('success');
                    } catch {
                      setVerifyState('error');
                    }
                  }}
                >
                  Verify & Load Report
                </Button>
              )}
            </div>
          </div>
        </CardBody>
      </Card>

      <Modal
        open={confirmRollbackOpen}
        onClose={() => setConfirmRollbackOpen(false)}
        title="Confirm Reverse-Order Rollback"
      >
        <div style={{ display: 'grid', gap: '1rem' }}>
          <Text variant="muted">
            RingCraft will revert executed mutations for run <CodeText>{run.run_id}</CodeText> in
            reverse order using saved <CodeText>.rings_undo</CodeText> snapshots. Modified files
            with checksum conflicts will be flagged safely.
          </Text>
          <div className="auth-row-between">
            <Button variant="ghost" onClick={() => setConfirmRollbackOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              onClick={async () => {
                setConfirmRollbackOpen(false);
                setRollbackState('loading');
                try {
                  await onRollback();
                  setRollbackState('success');
                } catch {
                  setRollbackState('error');
                }
              }}
            >
              Confirm Rollback
            </Button>
          </div>
        </div>
      </Modal>
    </>
  );
}
