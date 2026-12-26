import { apiRequest } from './api';
import type {
  AuthenticatedUser,
  DemoAccountOption,
  DemoAdminInfo,
  DemoCitizenInfo,
} from '../types/auth';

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

export async function fetchDemoAdminInfo(): Promise<DemoAdminInfo> {
  return apiRequest<DemoAdminInfo>('/auth/demo-admin-info', { skipAuth: true });
}

export async function requestDemoAdminLogin(
  email: string,
  password: string
): Promise<DemoTokenResponse> {
  return apiRequest<DemoTokenResponse>('/auth/demo-admin-login', {
    method: 'POST',
    skipAuth: true,
    body: JSON.stringify({ email, password }),
  });
}

export async function fetchDemoCitizenInfo(): Promise<DemoCitizenInfo> {
  return apiRequest<DemoCitizenInfo>('/auth/demo-citizen-info', { skipAuth: true });
}

export async function requestDemoCitizenLogin(
  email: string,
  password: string
): Promise<DemoTokenResponse> {
  return apiRequest<DemoTokenResponse>('/auth/demo-citizen-login', {
    method: 'POST',
    skipAuth: true,
    body: JSON.stringify({ email, password }),
  });
}
