import { apiRequest, CLOUD_API_BASE_URL, LOCAL_API_BASE_URL } from './client';
import { dedupedFetch, invalidateCache } from './cache';

export interface ProviderStatusItem {
  provider: string;
  configured: boolean;
  package_installed: boolean;
  model: string;
  status: string;
}

export interface ProvidersStatusResponse {
  providers: ProviderStatusItem[];
  fallback_order?: string[];
}

export interface ReadinessResponse {
  status: string;
  app_mode?: string;
  checks?: Record<string, unknown>;
}

export interface CloudWorkflowItem {
  workflow_id: string;
  owner_uid: string;
  name: string;
  description: string;
  category: string;
  visibility: 'PRIVATE' | 'PUBLIC';
  publication_status: 'DRAFT' | 'PUBLISHED' | 'ARCHIVED';
  latest_version_id: string | null;
  latest_version_number: number;
  created_at: string;
  updated_at: string;
}

export interface CloudLibraryEntry {
  workflow_id: string;
  version_id: string;
  source: string;
  added_at: string | null;
}

export interface RegisteredSandboxBinding {
  binding_id: string;
  binding_key: string;
  display_label: string;
  resource_type: string;
  verification_status: string;
}

export interface SandboxGenerateResponse {
  sandbox_id: string;
  scenario: 'normal' | 'mutated' | 'security';
  status: string;
  entry_count: number;
  workspace_label?: string;
  registered_bindings?: RegisteredSandboxBinding[];
}

export interface WorkflowRunSummaryRead {
  id: string;
  workflow_version_id: string;
  workflow_name: string;
  execution_plan_id: string;
  profile_id: string;
  status: string;
  pending_approvals_count: number;
  started_at: string | null;
  completed_at: string | null;
}

export interface RunStepStatus {
  step_execution_id: string;
  step_key: string;
  sequence_number: number;
  action: string;
  status: string;
  verification_status: string;
}

export interface WorkflowRunDetail {
  run_id: string;
  workflow_version_id: string;
  execution_plan_id: string;
  profile_id: string;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  failure_summary: string | null;
  steps: RunStepStatus[];
  pending_approvals: Array<{ id: string; action: string; status: string }>;
}

export interface AuditLogItem {
  id: string;
  event_type: string;
  severity: string;
  sequence_number: number;
  message: string;
  created_at: string;
}

export function fetchProvidersStatus(signal?: AbortSignal): Promise<ProvidersStatusResponse> {
  return dedupedFetch(
    'health:providers',
    () =>
      apiRequest<ProvidersStatusResponse>('/health/providers', {
        baseUrl: LOCAL_API_BASE_URL,
        signal,
      }),
    60_000,
  );
}

export function fetchReadiness(signal?: AbortSignal): Promise<ReadinessResponse> {
  return dedupedFetch(
    'health:ready',
    () =>
      apiRequest<ReadinessResponse>('/health/ready', {
        baseUrl: LOCAL_API_BASE_URL,
        signal,
      }),
    30_000,
  );
}

export function fetchMyCloudWorkflows(
  idToken: string,
  limit = 10,
  signal?: AbortSignal,
): Promise<CloudWorkflowItem[]> {
  return dedupedFetch(
    `cloud:workflows:${limit}`,
    () =>
      apiRequest<CloudWorkflowItem[]>(`/cloud/workflows?limit=${limit}`, {
        bearerToken: idToken,
        baseUrl: CLOUD_API_BASE_URL,
        signal,
      }),
    20_000,
  );
}

export function fetchMyCloudLibrary(
  idToken: string,
  limit = 10,
  signal?: AbortSignal,
): Promise<CloudLibraryEntry[]> {
  return dedupedFetch(
    `cloud:library:${limit}`,
    () =>
      apiRequest<CloudLibraryEntry[]>(`/cloud/library?limit=${limit}`, {
        bearerToken: idToken,
        baseUrl: CLOUD_API_BASE_URL,
        signal,
      }),
    20_000,
  );
}

export function fetchPublicWorkflows(
  idToken: string,
  limit = 10,
  signal?: AbortSignal,
): Promise<CloudWorkflowItem[]> {
  return dedupedFetch(
    `cloud:discover:${limit}`,
    () =>
      apiRequest<CloudWorkflowItem[]>(`/cloud/discover?limit=${limit}`, {
        bearerToken: idToken,
        baseUrl: CLOUD_API_BASE_URL,
        signal,
      }),
    30_000,
  );
}

export async function createCloudWorkflow(
  idToken: string,
  payload: { name: string; description: string; category: string },
): Promise<CloudWorkflowItem> {
  const created = await apiRequest<CloudWorkflowItem>('/cloud/workflows', {
    method: 'POST',
    bearerToken: idToken,
    body: payload,
    baseUrl: CLOUD_API_BASE_URL,
  });
  invalidateCache('cloud:workflows');
  return created;
}

export async function publishCloudWorkflow(
  idToken: string,
  workflowId: string,
): Promise<CloudWorkflowItem> {
  const updated = await apiRequest<CloudWorkflowItem>(`/cloud/workflows/${workflowId}/publish`, {
    method: 'POST',
    bearerToken: idToken,
    baseUrl: CLOUD_API_BASE_URL,
  });
  invalidateCache('cloud:');
  return updated;
}

export async function importPublicWorkflowVersion(
  idToken: string,
  workflowId: string,
  versionId: string,
): Promise<unknown> {
  const res = await apiRequest(`/cloud/discover/${workflowId}/versions/${versionId}/import`, {
    method: 'POST',
    bearerToken: idToken,
    baseUrl: CLOUD_API_BASE_URL,
  });
  invalidateCache('cloud:library');
  return res;
}

export function generateSyntheticSandbox(
  localToken: string,
  scenario: 'normal' | 'mutated' | 'security',
  profileId?: string,
  bindAs = 'workspace',
): Promise<SandboxGenerateResponse> {
  return apiRequest<SandboxGenerateResponse>('/sandbox/generate', {
    method: 'POST',
    localToken,
    body: profileId ? { scenario, profile_id: profileId, bind_as: bindAs } : { scenario },
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function fetchLocalRuns(
  localToken: string,
  profileId?: string,
  limit = 20,
  signal?: AbortSignal,
): Promise<WorkflowRunSummaryRead[]> {
  const qs = new URLSearchParams({ limit: String(limit) });
  if (profileId) qs.set('profile_id', profileId);
  return apiRequest<WorkflowRunSummaryRead[]>(`/runs?${qs.toString()}`, {
    localToken,
    baseUrl: LOCAL_API_BASE_URL,
    signal,
  });
}

export function fetchRunDetail(
  localToken: string,
  runId: string,
  profileId: string,
  signal?: AbortSignal,
): Promise<WorkflowRunDetail> {
  return apiRequest<WorkflowRunDetail>(
    `/runs/${encodeURIComponent(runId)}?profile_id=${encodeURIComponent(profileId)}`,
    {
      localToken,
      baseUrl: LOCAL_API_BASE_URL,
      signal,
    },
  );
}

export function fetchRunAuditLogs(
  localToken: string,
  runId: string,
  profileId: string,
  limit = 20,
  offset = 0,
  signal?: AbortSignal,
): Promise<AuditLogItem[]> {
  return apiRequest<AuditLogItem[]>(
    `/runs/${encodeURIComponent(runId)}/logs?profile_id=${encodeURIComponent(profileId)}&limit=${limit}&offset=${offset}`,
    {
      localToken,
      baseUrl: LOCAL_API_BASE_URL,
      signal,
    },
  );
}
