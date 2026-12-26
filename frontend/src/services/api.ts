import { APP_CONFIG } from '../utils/constants';
import type { ApiErrorEnvelope } from '../types/api';

export class ApiClientError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(status: number, code: string, message: string, details?: unknown) {
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let accessTokenGetter: (() => string | null) | null = null;

export function registerAccessTokenGetter(getter: () => string | null): void {
  accessTokenGetter = getter;
}

interface RequestOptions extends RequestInit {
  skipAuth?: boolean;
}

export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { skipAuth = false, headers: customHeaders, ...rest } = options;
  const headers = new Headers(customHeaders);

  if (!headers.has('Content-Type') && rest.body && !(rest.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }

  if (!skipAuth && accessTokenGetter) {
    const token = accessTokenGetter();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
  }

  const url = `${APP_CONFIG.apiBaseUrl}${path.startsWith('/') ? path : `/${path}`}`;
  const response = await fetch(url, { ...rest, headers });

  if (!response.ok) {
    let code = `HTTP_${response.status}`;
    let message = 'Unable to complete the request. Please try again.';
    let details: unknown;

    try {
      const payload = (await response.json()) as Partial<ApiErrorEnvelope>;
      if (payload.error) {
        code = payload.error.code || code;
        message = payload.error.message || message;
        details = payload.error.details;
      }
    } catch {
      // Response body was not JSON; keep safe fallback message.
    }

    throw new ApiClientError(response.status, code, message, details);
  }

  return (await response.json()) as T;
}
