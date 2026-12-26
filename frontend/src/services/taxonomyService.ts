import { apiRequest } from './api';
import type { HealthResponse } from '../types/api';
import type {
  AdministrativeRegion,
  DepartmentSummary,
  GovernmentLevel,
  IssueCategory,
  PublicProject,
} from '../types/taxonomy';

export async function fetchHealth(): Promise<HealthResponse> {
  return apiRequest<HealthResponse>('/health', { skipAuth: true });
}

export async function fetchCategories(): Promise<{ items: IssueCategory[]; data_notice: string }> {
  return apiRequest('/categories', { skipAuth: true });
}

export async function fetchGovernmentLevels(): Promise<{
  items: GovernmentLevel[];
  data_notice: string;
}> {
  return apiRequest('/government-levels', { skipAuth: true });
}

export async function fetchRegions(): Promise<{
  items: AdministrativeRegion[];
  data_notice: string;
}> {
  return apiRequest('/regions', { skipAuth: true });
}

export async function fetchDepartments(): Promise<{
  items: DepartmentSummary[];
  data_notice: string;
}> {
  return apiRequest('/departments', { skipAuth: true });
}

export async function fetchPublicProjects(): Promise<{
  items: PublicProject[];
  data_notice: string;
}> {
  return apiRequest('/public/projects', { skipAuth: true });
}
