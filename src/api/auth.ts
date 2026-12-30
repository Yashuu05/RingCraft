import type {
  CapabilitiesResponse,
  CloudProfileRead,
  CloudProfileUpdate,
} from '../types/api';
import { apiRequest, CLOUD_API_BASE_URL, LOCAL_API_BASE_URL } from './client';

export function fetchCapabilities(): Promise<CapabilitiesResponse> {
  return apiRequest<CapabilitiesResponse>('/capabilities', {
    baseUrl: LOCAL_API_BASE_URL,
  });
}

export function bootstrapCloudProfile(idToken: string): Promise<CloudProfileRead> {
  return apiRequest<CloudProfileRead>('/auth/bootstrap', {
    method: 'POST',
    bearerToken: idToken,
    baseUrl: CLOUD_API_BASE_URL,
  });
}

export function getMyCloudProfile(idToken: string): Promise<CloudProfileRead> {
  return apiRequest<CloudProfileRead>('/auth/me', {
    method: 'GET',
    bearerToken: idToken,
    baseUrl: CLOUD_API_BASE_URL,
  });
}

export function updateMyCloudPreferences(
  idToken: string,
  payload: CloudProfileUpdate,
): Promise<CloudProfileRead> {
  return apiRequest<CloudProfileRead>('/auth/me/preferences', {
    method: 'PATCH',
    bearerToken: idToken,
    body: payload,
    baseUrl: CLOUD_API_BASE_URL,
  });
}
