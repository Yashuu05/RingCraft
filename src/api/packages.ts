import { apiRequest, LOCAL_API_BASE_URL } from './client';

export interface PackageExportResponse {
  workflow_version_id: string;
  package_name: string;
  package_checksum: string;
  package_size_bytes: number;
  package_base64: string;
}

export interface PackageImportResponse {
  workflow_id: string;
  workflow_version_id: string;
  package_id: string;
  package_checksum: string;
  validation_status: string;
  manifest: {
    package_name: string;
    description: string;
    category: string;
    supported_tools: string[];
    required_binding_keys: string[];
    required_inputs: string[];
  };
}

export interface PackageInstallResponse {
  status: string;
  workflow_version_id: string;
  execution_plan_id: string | null;
  plan_revision: number | null;
  plan_hash: string | null;
  preferred_language: string;
  clarification_requirements: string[];
  errors: string[];
}

export function exportWorkflowPackage(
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

export function importWorkflowPackage(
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

export function installWorkflowPackage(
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
