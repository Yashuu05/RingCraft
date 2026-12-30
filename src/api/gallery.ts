import { apiRequest, CLOUD_API_BASE_URL } from './client';
import type { CloudLibraryEntry, CloudWorkflowItem } from './dashboard';

export interface CloudWorkflowVersionRead {
  version_id: string;
  workflow_id: string;
  version_number: number;
  schema_version: string;
  portable_definition: {
    goal_template?: string;
    required_binding_keys?: string[];
    steps_template?: Array<{ action?: string }>;
  };
  permission_manifest: Record<string, unknown>;
  content_hash: string;
  created_by_uid: string;
  created_at: string | null;
}

export interface CloudStatusResponse {
  app_mode: 'LOCAL' | 'CLOUD' | 'TEST';
  sdk_installed: boolean;
  firebase_enabled: boolean;
  project_id_configured: boolean;
  app_initialized: boolean;
  auth_enabled: boolean;
  firestore_enabled: boolean;
  storage_enabled: boolean;
  auth_verification_status: string;
  firestore_verification_status: string;
  storage_verification_status: string;
}

export function fetchCloudStatus(signal?: AbortSignal): Promise<CloudStatusResponse> {
  return apiRequest<CloudStatusResponse>('/cloud/status', {
    baseUrl: CLOUD_API_BASE_URL,
    signal,
  });
}

export function discoverCloudWorkflows(
  idToken: string,
  category?: string,
  limit = 25,
  signal?: AbortSignal,
): Promise<CloudWorkflowItem[]> {
  const qs = new URLSearchParams({ limit: String(limit) });
  if (category) qs.set('category', category);
  return apiRequest<CloudWorkflowItem[]>(`/cloud/discover?${qs.toString()}`, {
    bearerToken: idToken,
    baseUrl: CLOUD_API_BASE_URL,
    signal,
  });
}

export function inspectPublicWorkflowVersion(
  idToken: string,
  workflowId: string,
  versionId: string,
): Promise<CloudWorkflowVersionRead> {
  return apiRequest<CloudWorkflowVersionRead>(
    `/cloud/discover/${encodeURIComponent(workflowId)}/versions/${encodeURIComponent(versionId)}`,
    { bearerToken: idToken, baseUrl: CLOUD_API_BASE_URL },
  );
}

export function importSharedCloudVersion(
  idToken: string,
  workflowId: string,
  versionId: string,
): Promise<CloudWorkflowVersionRead> {
  return apiRequest<CloudWorkflowVersionRead>(
    `/cloud/discover/${encodeURIComponent(workflowId)}/versions/${encodeURIComponent(versionId)}/import`,
    { method: 'POST', bearerToken: idToken, baseUrl: CLOUD_API_BASE_URL },
  );
}

export function fetchCloudLibrary(
  idToken: string,
  limit = 25,
  signal?: AbortSignal,
): Promise<CloudLibraryEntry[]> {
  return apiRequest<CloudLibraryEntry[]>(`/cloud/library?limit=${limit}`, {
    bearerToken: idToken,
    baseUrl: CLOUD_API_BASE_URL,
    signal,
  });
}
