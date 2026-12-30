import type { ApiErrorBody } from '../types/api';

const DEFAULT_API_BASE = 'http://127.0.0.1:8000/api/v1';

const viteEnv = (import.meta as { env?: Record<string, string | undefined> }).env;

export const CLOUD_API_BASE_URL =
  viteEnv?.VITE_CLOUD_API_BASE_URL?.replace(/\/$/, '') || DEFAULT_API_BASE;

export const LOCAL_API_BASE_URL =
  viteEnv?.VITE_LOCAL_API_BASE_URL?.replace(/\/$/, '') || DEFAULT_API_BASE;

export class RingCraftRequestError extends Error {
  readonly code: string;
  readonly status: number;
  readonly requestId?: string;

  constructor(code: string, message: string, status: number, requestId?: string) {
    super(message);
    this.name = 'RingCraftRequestError';
    this.code = code;
    this.status = status;
    this.requestId = requestId;
  }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH';
  body?: unknown;
  bearerToken?: string;
  localToken?: string;
  baseUrl?: string;
  signal?: AbortSignal;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const {
    method = 'GET',
    body,
    bearerToken,
    localToken,
    baseUrl = CLOUD_API_BASE_URL,
    signal,
  } = options;

  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };

  if (bearerToken) {
    headers.Authorization = `Bearer ${bearerToken}`;
  }
  if (localToken) {
    headers['X-RingCraft-Token'] = localToken;
  }

  let response: Response;
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch {
    throw new RingCraftRequestError(
      'NETWORK_UNREACHABLE',
      'Could not reach the RingCraft backend API. Verify the server is running.',
      0,
    );
  }

  if (!response.ok) {
    let parsed: ApiErrorBody | null = null;
    try {
      parsed = (await response.json()) as ApiErrorBody;
    } catch {
      parsed = null;
    }

    const code = parsed?.error?.code || `HTTP_${response.status}`;
    const message =
      parsed?.error?.message || `Request failed with status ${response.status}.`;
    const requestId =
      parsed?.error?.request_id || response.headers.get('X-Request-ID') || undefined;

    throw new RingCraftRequestError(code, message, response.status, requestId);
  }

  return (await response.json()) as T;
}
