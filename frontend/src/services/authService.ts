import { apiRequest } from './api';
import type { AuthenticatedUser, DemoAccountOption } from '../types/auth';

export interface DemoTokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: AuthenticatedUser;
  warning: string;
}

function authHeaders(accessToken?: string): HeadersInit | undefined {
  return accessToken ? { Authorization: `Bearer ${accessToken}` } : undefined;
}

export async function fetchCurrentUser(accessToken?: string): Promise<AuthenticatedUser> {
  return apiRequest<AuthenticatedUser>('/me', {
    skipAuth: Boolean(accessToken),
    headers: authHeaders(accessToken),
  });
}

export async function updateUserProfile(payload: {
  full_name?: string;
  phone?: string | null;
  preferred_language?: 'en' | 'ta';
}): Promise<AuthenticatedUser> {
  return apiRequest<AuthenticatedUser>('/me', {
    method: 'PATCH',
    body: JSON.stringify(payload),
  });
}

export async function syncUserProfile(
  payload: {
    full_name?: string;
    phone?: string | null;
    preferred_language?: string;
  },
  accessToken?: string
): Promise<AuthenticatedUser> {
  return apiRequest<AuthenticatedUser>('/auth/sync-profile', {
    method: 'POST',
    skipAuth: Boolean(accessToken),
    headers: authHeaders(accessToken),
    body: JSON.stringify(payload),
  });
}

export async function fetchDemoAccounts(): Promise<DemoAccountOption[]> {
  return apiRequest<DemoAccountOption[]>('/auth/demo-accounts', { skipAuth: true });
}

export async function requestDemoLogin(email: string): Promise<DemoTokenResponse> {
  return apiRequest<DemoTokenResponse>('/auth/demo-token', {
    method: 'POST',
    skipAuth: true,
    body: JSON.stringify({ email }),
  });
}
