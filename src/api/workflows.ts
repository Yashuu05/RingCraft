import { apiRequest, LOCAL_API_BASE_URL } from './client';
import type { AuditLogItem } from './dashboard';

export interface DryRunStepPreview {
  step_key: string;
  sequence_number: number;
  action: string;
  dependency_keys: string[];
  affected_paths: string[];
  planned_destinations: string[];
  required_permissions: string[];
  risk_level: 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL';
  approval_required: boolean;
  policy_status: 'READY' | 'MISSING_CONSENT' | 'BLOCKED';
  reason_code: string;
  message: string;
  rollback_supported: boolean;
}

export interface DryRunPermissionItem {
  resource_reference: string;
  operation: string;
  scope: string;
}

export interface DryRunPreviewResponse {
  execution_plan_id: string;
  workflow_version_id: string;
  plan_revision: number;
  plan_hash: string;
  plan_status: string;
  environment_fingerprint: string;
  environment_changed: boolean;
  can_approve: boolean;
  steps: DryRunStepPreview[];
  expected_outputs: Array<Record<string, unknown>>;
  required_permissions: DryRunPermissionItem[];
  missing_permissions: DryRunPermissionItem[];
  blocked_actions: string[];
  approval_required_steps: string[];
  rollback_available: boolean;
}

export interface PermissionConsentDecision {
  resource_reference: string;
  operation: string;
  scope: string;
  decision: 'GRANTED' | 'DENIED';
}

export interface PermissionConsentResponse {
  execution_plan_id: string;
  plan_hash: string;
  granted_count: number;
  denied_count: number;
}

export interface PlanApprovalResponse {
  execution_plan_id: string;
  plan_hash: string;
  status: string;
  approved_at: string | null;
}

export interface HITLApprovalRead {
  id: string;
  workflow_run_id: string;
  step_execution_id: string | null;
  action_type: string;
  resource_reference: string;
  reason_summary: string;
  status: string;
  created_at: string;
}

export interface RunStepStatusRead {
  step_execution_id: string;
  step_key: string;
  sequence_number: number;
  action: string;
  attempt_number: number;
  status: string;
  verification_status: string;
  error_code: string | null;
  error_summary: string | null;
}

export interface WorkflowRunDetailResponse {
  run_id: string;
  workflow_version_id: string;
  execution_plan_id: string;
  profile_id: string;
  thread_id: string;
  status: string;
  plan_hash: string;
  idempotency_key: string;
  started_at: string | null;
  completed_at: string | null;
  failure_code: string | null;
  failure_summary: string | null;
  steps: RunStepStatusRead[];
  pending_approvals: HITLApprovalRead[];
}

export interface RollbackResult {
  run_id: string;
  status: string;
  reverted_count: number;
  failed_count: number;
  skipped_count: number;
  messages: string[];
}

export interface ExecutionArtifactRead {
  id: string;
  display_name: string;
  resource_reference: string;
  content_type: string;
  size_bytes: number;
  checksum: string;
  verification_status: string;
}

export interface RunVerificationResponse {
  run_id: string;
  run_status: string;
  outcome: string;
  overall_verified: boolean;
  missing_outputs: string[];
  invalid_archives: string[];
  artifacts: ExecutionArtifactRead[];
}

export interface ExecutionReportResponse {
  run_id: string;
  objective: string;
  outcome: string;
  run_status: string;
  execution_duration_ms: number;
  rollback_available: boolean;
  summary_en: string;
  summary_hi: string;
  artifacts: ExecutionArtifactRead[];
  missing_outputs: string[];
  invalid_archives: string[];
}

export function previewExecutionPlan(
  localToken: string,
  profileId: string,
  executionPlanId: string,
): Promise<DryRunPreviewResponse> {
  return apiRequest<DryRunPreviewResponse>('/plans/dry-run', {
    method: 'POST',
    localToken,
    body: { profile_id: profileId, execution_plan_id: executionPlanId },
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function recordPlanConsent(
  localToken: string,
  payload: {
    profile_id: string;
    execution_plan_id: string;
    expected_plan_hash: string;
    decisions: PermissionConsentDecision[];
  },
): Promise<PermissionConsentResponse> {
  return apiRequest<PermissionConsentResponse>('/plans/consent', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function approveExecutionPlan(
  localToken: string,
  payload: {
    profile_id: string;
    execution_plan_id: string;
    expected_plan_hash: string;
  },
): Promise<PlanApprovalResponse> {
  return apiRequest<PlanApprovalResponse>('/plans/approve', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function startWorkflowRun(
  localToken: string,
  payload: {
    profile_id: string;
    execution_plan_id: string;
    expected_plan_hash: string;
    idempotency_key: string;
  },
): Promise<WorkflowRunDetailResponse> {
  return apiRequest<WorkflowRunDetailResponse>('/runs', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function getWorkflowRun(
  localToken: string,
  runId: string,
  profileId: string,
  signal?: AbortSignal,
): Promise<WorkflowRunDetailResponse> {
  return apiRequest<WorkflowRunDetailResponse>(
    `/runs/${encodeURIComponent(runId)}?profile_id=${encodeURIComponent(profileId)}`,
    { localToken, baseUrl: LOCAL_API_BASE_URL, signal },
  );
}

export function decideRunApproval(
  localToken: string,
  runId: string,
  approvalId: string,
  payload: { profile_id: string; decision: 'APPROVED' | 'REJECTED'; decision_reason?: string },
): Promise<WorkflowRunDetailResponse> {
  return apiRequest<WorkflowRunDetailResponse>(
    `/runs/${encodeURIComponent(runId)}/approvals/${encodeURIComponent(approvalId)}`,
    { method: 'POST', localToken, body: payload, baseUrl: LOCAL_API_BASE_URL },
  );
}

export function cancelWorkflowRun(
  localToken: string,
  runId: string,
  profileId: string,
  reason = 'Cancelled from RingCraft UI',
): Promise<WorkflowRunDetailResponse> {
  return apiRequest<WorkflowRunDetailResponse>(
    `/runs/${encodeURIComponent(runId)}/cancel`,
    {
      method: 'POST',
      localToken,
      body: { profile_id: profileId, reason },
      baseUrl: LOCAL_API_BASE_URL,
    },
  );
}

export function rollbackWorkflowRun(
  localToken: string,
  runId: string,
  profileId: string,
  reason = 'User requested rollback',
): Promise<RollbackResult> {
  return apiRequest<RollbackResult>(
    `/runs/${encodeURIComponent(runId)}/rollback`,
    {
      method: 'POST',
      localToken,
      body: { profile_id: profileId, reason },
      baseUrl: LOCAL_API_BASE_URL,
    },
  );
}

export function verifyWorkflowRun(
  localToken: string,
  runId: string,
  profileId: string,
): Promise<RunVerificationResponse> {
  return apiRequest<RunVerificationResponse>(
    `/runs/${encodeURIComponent(runId)}/verify?profile_id=${encodeURIComponent(profileId)}`,
    { method: 'POST', localToken, baseUrl: LOCAL_API_BASE_URL },
  );
}

export function getWorkflowRunReport(
  localToken: string,
  runId: string,
  profileId: string,
): Promise<ExecutionReportResponse> {
  return apiRequest<ExecutionReportResponse>(
    `/runs/${encodeURIComponent(runId)}/report?profile_id=${encodeURIComponent(profileId)}`,
    { localToken, baseUrl: LOCAL_API_BASE_URL },
  );
}

export function getWorkflowRunLogs(
  localToken: string,
  runId: string,
  profileId: string,
  limit = 50,
  offset = 0,
): Promise<AuditLogItem[]> {
  return apiRequest<AuditLogItem[]>(
    `/runs/${encodeURIComponent(runId)}/logs?profile_id=${encodeURIComponent(profileId)}&limit=${limit}&offset=${offset}`,
    { localToken, baseUrl: LOCAL_API_BASE_URL },
  );
}

export interface PackageExportResponse {
  package_id: string;
  workflow_version_id: string;
  package_name: string;
  package_format: string;
  package_schema_version: string;
  package_checksum: string;
  package_size_bytes: number;
  package_base64: string;
}

export interface PackageImportResponse {
  package_id: string;
  workflow_id: string;
  workflow_version_id: string;
  workflow_name: string;
  package_checksum: string;
  validation_status: string;
  required_binding_keys: string[];
  required_permissions_count: number;
  inherited_permissions_count: number;
}

export interface PackageInstallResponse {
  status: 'planned' | 'clarification_required' | 'rejected';
  workflow_version_id: string;
  execution_plan_id: string | null;
  plan_hash: string | null;
  missing_bindings: string[];
  clarification_requirements: string[];
  requires_fresh_consent: boolean;
  inherited_permissions_count: number;
  errors: string[];
}

export function exportRingflowPackage(
  localToken: string,
  payload: { profile_id: string; workflow_version_id: string; package_name?: string },
): Promise<PackageExportResponse> {
  return apiRequest<PackageExportResponse>('/packages/export', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function importRingflowPackage(
  localToken: string,
  payload: { profile_id: string; package_base64: string; source_type?: 'LOCAL' | 'CLOUD' },
): Promise<PackageImportResponse> {
  return apiRequest<PackageImportResponse>('/packages/import', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function installRingflowWorkflow(
  localToken: string,
  payload: { profile_id: string; workflow_version_id: string; goal_override?: string },
): Promise<PackageInstallResponse> {
  return apiRequest<PackageInstallResponse>('/packages/install', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export interface LocalUserProfileRead {
  id: string;
  firebase_uid?: string | null;
  display_name: string;
  preferred_language: string;
  timezone: string;
  preferences_json: Record<string, unknown>;
  status: 'ACTIVE' | 'DISABLED' | string;
  created_at: string;
  updated_at: string;
}

export interface EnvironmentBindingRead {
  id: string;
  profile_id: string;
  binding_key: string;
  resource_type: 'DIRECTORY' | 'FILE' | 'APPLICATION' | 'OTHER' | string;
  display_label: string;
  verification_status: string;
  last_verified_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ExecutionPlanSummaryRead {
  id: string;
  workflow_version_id: string;
  profile_id: string;
  plan_revision: number;
  plan_hash: string;
  status: string;
  created_at: string;
}

export interface PlanGenerateRequest {
  profile_id: string;
  goal: string;
  required_inputs?: string[];
  requested_paths?: string[];
}

export interface PlanGenerateScanSummary {
  summary: string;
  available_inputs: string[];
  discovered_files?: string[];
  missing_inputs: string[];
  ambiguous_inputs: string[];
  blocked_sensitive_count: number;
}

export interface ClarificationCandidate {
  binding_key: string;
  relative_path: string;
  name: string;
  confidence: number;
  match_reason: string;
}

export interface ClarificationItem {
  input_name: string;
  status: 'FOUND' | 'MISSING' | 'AMBIGUOUS';
  evidence: string;
  candidates: ClarificationCandidate[];
}

export interface PlanGenerateResponse {
  status: 'planned' | 'clarification_required';
  profile_id: string;
  workflow_id: string | null;
  workflow_version_id: string | null;
  execution_plan_id: string | null;
  plan_hash: string | null;
  plan_status: string | null;
  superseded_plan_id?: string | null;
  plan_revision?: number | null;
  step_count: number;
  required_permissions_count: number;
  scan_summary: PlanGenerateScanSummary;
  clarification_requirements: string[];
  clarification_items?: ClarificationItem[];
  errors: string[];
}

export interface PlanClarifyRequest {
  profile_id: string;
  goal: string;
  required_inputs?: string[];
  requested_paths?: string[];
  clarifications: Record<string, string>;
}

export interface PlanReplanRequest {
  profile_id: string;
  execution_plan_id: string;
  resolution_strategy: 'adapt_destination' | 'rescan_bindings' | 'select_candidate';
  clarifications?: Record<string, string>;
  replan_attempt?: number;
}

export function listLocalProfiles(
  localToken: string,
  signal?: AbortSignal,
): Promise<LocalUserProfileRead[]> {
  return apiRequest<LocalUserProfileRead[]>('/profiles', {
    method: 'GET',
    localToken,
    baseUrl: LOCAL_API_BASE_URL,
    signal,
  });
}

export function createLocalProfile(
  localToken: string,
  payload: { display_name: string; preferred_language?: string; timezone?: string },
): Promise<LocalUserProfileRead> {
  return apiRequest<LocalUserProfileRead>('/profiles', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function listProfileBindings(
  localToken: string,
  profileId: string,
  signal?: AbortSignal,
): Promise<EnvironmentBindingRead[]> {
  return apiRequest<EnvironmentBindingRead[]>(
    `/profiles/${encodeURIComponent(profileId)}/bindings`,
    {
      method: 'GET',
      localToken,
      baseUrl: LOCAL_API_BASE_URL,
      signal,
    },
  );
}

export function createProfileBinding(
  localToken: string,
  profileId: string,
  payload: {
    binding_key: string;
    resource_type: 'DIRECTORY' | 'FILE' | 'APPLICATION' | 'OTHER';
    local_reference: string;
    display_label: string;
  },
): Promise<EnvironmentBindingRead> {
  return apiRequest<EnvironmentBindingRead>(
    `/profiles/${encodeURIComponent(profileId)}/bindings`,
    {
      method: 'POST',
      localToken,
      body: payload,
      baseUrl: LOCAL_API_BASE_URL,
    },
  );
}

export function listProfilePlans(
  localToken: string,
  profileId: string,
  signal?: AbortSignal,
): Promise<ExecutionPlanSummaryRead[]> {
  return apiRequest<ExecutionPlanSummaryRead[]>(
    `/profiles/${encodeURIComponent(profileId)}/plans`,
    {
      method: 'GET',
      localToken,
      baseUrl: LOCAL_API_BASE_URL,
      signal,
    },
  );
}

export function generateExecutionPlan(
  localToken: string,
  payload: PlanGenerateRequest,
  signal?: AbortSignal,
): Promise<PlanGenerateResponse> {
  return apiRequest<PlanGenerateResponse>('/plans/generate', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
    signal,
  });
}

export function clarifyExecutionPlan(
  localToken: string,
  payload: PlanClarifyRequest,
  signal?: AbortSignal,
): Promise<PlanGenerateResponse> {
  return apiRequest<PlanGenerateResponse>('/plans/clarify', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
    signal,
  });
}

export function replanExecutionPlan(
  localToken: string,
  payload: PlanReplanRequest,
  signal?: AbortSignal,
): Promise<PlanGenerateResponse> {
  return apiRequest<PlanGenerateResponse>('/plans/replan', {
    method: 'POST',
    localToken,
    body: payload,
    baseUrl: LOCAL_API_BASE_URL,
    signal,
  });
}

export interface LocalWorkflowVersionSummaryRead {
  id: string;
  version_number: number;
  goal_template: string;
  schema_version: string;
  content_hash: string;
  created_at: string;
}

export interface LocalWorkflowSummaryRead {
  id: string;
  name: string;
  description: string;
  category: string;
  source: string;
  status: string;
  created_at: string;
  updated_at: string;
  versions: LocalWorkflowVersionSummaryRead[];
}

export function listProfileWorkflows(
  localToken: string,
  profileId: string,
  signal?: AbortSignal,
): Promise<LocalWorkflowSummaryRead[]> {
  return apiRequest<LocalWorkflowSummaryRead[]>(
    `/profiles/${encodeURIComponent(profileId)}/workflows`,
    {
      method: 'GET',
      localToken,
      baseUrl: LOCAL_API_BASE_URL,
      signal,
    },
  );
}
