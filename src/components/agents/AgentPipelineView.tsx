import type { DryRunPreviewResponse, WorkflowRunDetailResponse } from '../../api/workflows';
import { Badge, ProgressBar, Text } from '../../design-system';

interface AgentPipelineViewProps {
  preview: DryRunPreviewResponse | null;
  run: WorkflowRunDetailResponse | null;
  verified: boolean;
}

type StageState = 'pending' | 'active' | 'waiting' | 'done' | 'error';

export default function AgentPipelineView({
  preview,
  run,
  verified,
}: AgentPipelineViewProps) {
  const totalSteps = run?.steps.length ?? preview?.steps.length ?? 0;
  const completedSteps =
    run?.steps.filter((s) => s.status === 'SUCCEEDED').length ?? 0;
  const measurablePct =
    run && totalSteps > 0 ? Math.round((completedSteps / totalSteps) * 100) : undefined;

  const stage1: StageState = preview ? 'done' : 'active';
  const stage2: StageState = !preview
    ? 'pending'
    : preview.plan_status === 'APPROVED' || Boolean(run)
      ? 'done'
      : 'active';
  const stage3: StageState = !run
    ? 'pending'
    : run.status === 'AWAITING_APPROVAL'
      ? 'waiting'
      : run.status === 'FAILED'
        ? 'error'
        : run.status === 'COMPLETED' || run.status === 'ROLLED_BACK'
          ? 'done'
          : 'active';
  const stage4: StageState = verified
    ? 'done'
    : run && (run.status === 'COMPLETED' || run.status === 'COMPLETED_WITH_ERRORS')
      ? 'active'
      : 'pending';

  const stages: Array<{ num: string; title: string; subtitle: string; state: StageState }> = [
    {
      num: '01',
      title: 'Policy & Path Check',
      subtitle: 'Deterministic dry-run over declared bindings',
      state: stage1,
    },
    {
      num: '02',
      title: 'Consent & Plan Lock',
      subtitle: 'Explicit permissions bound to plan hash',
      state: stage2,
    },
    {
      num: '03',
      title: 'Guarded Execution',
      subtitle: 'Snapshots, 14 guarded tools & HITL pauses',
      state: stage3,
    },
    {
      num: '04',
      title: 'Verify & Report',
      subtitle: 'Output checksums & English / Hindi summary',
      state: stage4,
    },
  ];

  const toneFor = (state: StageState) => {
    if (state === 'done') return 'ok';
    if (state === 'waiting') return 'ask';
    if (state === 'error') return 'stop';
    if (state === 'active') return 'info';
    return 'neutral';
  };

  return (
    <div style={{ display: 'grid', gap: '1rem' }}>
      <ol className="agent-pipeline" aria-label="Agent orchestration stages">
        {stages.map((st) => (
          <li key={st.num} className={`agent-stage is-${st.state}`}>
            <div className="auth-row-between">
              <span className="flow-step">{st.num}</span>
              <Badge tone={toneFor(st.state)} dot pulse={st.state === 'active'}>
                {st.state === 'waiting'
                  ? 'Awaiting Approval'
                  : st.state === 'done'
                    ? 'Complete'
                    : st.state === 'active'
                      ? 'Active'
                      : st.state === 'error'
                        ? 'Attention'
                        : 'Pending'}
              </Badge>
            </div>
            <h3 style={{ marginTop: '0.55rem', fontSize: '1.02rem' }}>{st.title}</h3>
            <p className="ds-text--caption" style={{ marginTop: '0.25rem' }}>
              {st.subtitle}
            </p>
          </li>
        ))}
      </ol>

      {run && totalSteps > 0 && (
        <div style={{ display: 'grid', gap: '0.45rem' }}>
          <div className="auth-row-between">
            <Text variant="caption">
              Measurable Step Progress: {completedSteps} of {totalSteps} steps succeeded
            </Text>
            <Text variant="caption">{measurablePct}%</Text>
          </div>
          <ProgressBar
            value={measurablePct}
            label="Workflow step completion progress"
          />
        </div>
      )}
    </div>
  );
}
