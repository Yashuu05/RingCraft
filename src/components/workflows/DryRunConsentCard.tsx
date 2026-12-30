import { useEffect, useState } from 'react';
import type {
  DryRunPermissionItem,
  DryRunPreviewResponse,
  PermissionConsentDecision,
} from '../../api/workflows';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  Checkbox,
  CodeText,
  Heading,
  Text,
} from '../../design-system';
import type { ButtonAsyncState } from '../../design-system';

interface DryRunConsentCardProps {
  preview: DryRunPreviewResponse;
  onConsent: (decisions: PermissionConsentDecision[]) => Promise<void>;
  onApprove: () => Promise<void>;
  onStartRun: () => Promise<void>;
}

function permKey(p: DryRunPermissionItem) {
  return `${p.resource_reference}::${p.operation}::${p.scope}`;
}

export default function DryRunConsentCard({
  preview,
  onConsent,
  onApprove,
  onStartRun,
}: DryRunConsentCardProps) {
  const [grantedMap, setGrantedMap] = useState<Record<string, boolean>>({});
  const [consentState, setConsentState] = useState<ButtonAsyncState>('idle');
  const [approveState, setApproveState] = useState<ButtonAsyncState>('idle');
  const [runState, setRunState] = useState<ButtonAsyncState>('idle');

  useEffect(() => {
    const initial: Record<string, boolean> = {};
    const highRiskOps = new Set(['MOVE', 'DELETE', 'ARCHIVE', 'OVERWRITE']);
    for (const p of preview.missing_permissions) {
      initial[permKey(p)] = !highRiskOps.has(p.operation.toUpperCase());
    }
    setGrantedMap(initial);
    setConsentState('idle');
    setApproveState('idle');
    setRunState('idle');
  }, [preview.execution_plan_id, preview.plan_hash, preview.missing_permissions]);

  const handleConsent = async () => {
    if (consentState === 'loading' || preview.missing_permissions.length === 0) return;
    setConsentState('loading');
    try {
      const decisions: PermissionConsentDecision[] = preview.missing_permissions.map((p) => ({
        resource_reference: p.resource_reference,
        operation: p.operation,
        scope: p.scope,
        decision: grantedMap[permKey(p)] ? 'GRANTED' : 'DENIED',
      }));
      await onConsent(decisions);
      setConsentState('success');
    } catch {
      setConsentState('error');
    }
  };

  const handleApprove = async () => {
    if (approveState === 'loading') return;
    setApproveState('loading');
    try {
      await onApprove();
      setApproveState('success');
    } catch {
      setApproveState('error');
    }
  };

  const handleStart = async () => {
    if (runState === 'loading') return;
    setRunState('loading');
    try {
      await onStartRun();
      setRunState('success');
    } catch {
      setRunState('error');
    }
  };

  return (
    <Card variant="elevated">
      <CardHeader>
        <div className="auth-row-between">
          <div>
            <Text variant="eyebrow">Dry-Run Preview · Revision {preview.plan_revision}</Text>
            <Heading as="h2" size="h4">
              Plan <CodeText>{preview.execution_plan_id}</CodeText>
            </Heading>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <Badge tone={preview.plan_status === 'APPROVED' ? 'ok' : 'info'}>
              {preview.plan_status}
            </Badge>
            <Badge tone={preview.rollback_available ? 'ok' : 'neutral'}>
              {preview.rollback_available ? 'Rollback Available' : 'No Rollback'}
            </Badge>
          </div>
        </div>
      </CardHeader>

      <CardBody>
        <div style={{ display: 'grid', gap: '1.25rem' }}>
          <div className="ds-text--muted">
            Plan Hash: <CodeText>{preview.plan_hash.slice(0, 16)}…</CodeText>
          </div>

          {preview.environment_changed && (
            <div className="auth-notice auth-notice--warn" role="alert">
              Environment bindings changed since this plan was drafted. Replanning is required
              before approval.
            </div>
          )}

          {preview.blocked_actions.length > 0 && (
            <div className="auth-notice auth-notice--warn" role="alert">
              <strong>Blocked actions:</strong> {preview.blocked_actions.join(', ')}
            </div>
          )}

          <ul className="dash-item-list" aria-label="Planned execution steps">
            {preview.steps.map((step) => {
              const tone =
                step.policy_status === 'READY'
                  ? 'ok'
                  : step.policy_status === 'MISSING_CONSENT'
                    ? 'ask'
                    : 'stop';
              return (
                <li key={step.step_key}>
                  <div style={{ minWidth: 0 }}>
                    <div>
                      <strong>
                        {step.sequence_number}. {step.action}
                      </strong>{' '}
                      <CodeText>{step.step_key}</CodeText>
                    </div>
                    <p className="ds-text--muted">{step.message}</p>
                    {step.affected_paths.length > 0 && (
                      <p className="ds-text--caption">
                        Paths: {step.affected_paths.join(', ')}
                      </p>
                    )}
                  </div>
                  <div className="dash-row-actions">
                    <Badge tone="neutral">{step.risk_level}</Badge>
                    {step.approval_required && <Badge tone="ask">HITL</Badge>}
                    <Badge tone={tone}>{step.policy_status}</Badge>
                  </div>
                </li>
              );
            })}
          </ul>

          {preview.missing_permissions.length > 0 && (
            <div className="auth-notice" style={{ background: 'var(--mist)' }}>
              <strong>Missing Permission Consent</strong>
              <div style={{ display: 'grid', gap: '0.6rem' }}>
                {preview.missing_permissions.map((perm) => {
                  const key = permKey(perm);
                  return (
                    <Checkbox
                      key={key}
                      checked={Boolean(grantedMap[key])}
                      onChange={(e) =>
                        setGrantedMap((prev) => ({ ...prev, [key]: e.target.checked }))
                      }
                      label={`Allow ${perm.operation} on ${perm.resource_reference} (${perm.scope})`}
                    />
                  );
                })}
              </div>
              <div>
                <Button
                  size="sm"
                  variant="primary"
                  asyncState={consentState}
                  loadingLabel="Recording…"
                  successLabel="Consent recorded"
                  onClick={handleConsent}
                >
                  Submit Consent Decisions
                </Button>
              </div>
            </div>
          )}

          <div className="auth-row-between">
            <Button
              variant="subtle"
              asyncState={approveState}
              loadingLabel="Approving…"
              successLabel="Approved"
              disabled={!preview.can_approve || preview.plan_status === 'APPROVED'}
              onClick={handleApprove}
            >
              {preview.plan_status === 'APPROVED' ? 'Plan Approved' : 'Approve Exact Plan'}
            </Button>

            <Button
              variant="primary"
              asyncState={runState}
              loadingLabel="Starting…"
              successLabel="Run started"
              disabled={preview.plan_status !== 'APPROVED'}
              onClick={handleStart}
            >
              Start Controlled Execution
            </Button>
          </div>
        </div>
      </CardBody>
    </Card>
  );
}
