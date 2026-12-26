export type RoleCode =
  | 'public_visitor'
  | 'citizen'
  | 'dept_operator'
  | 'dept_supervisor'
  | 'district_admin'
  | 'state_admin'
  | 'central_admin'
  | 'platform_admin';

export interface UserRoleAssignment {
  role_code: RoleCode;
  role_name: string;
  region_id: string | null;
  region_name: string | null;
  department_id: string | null;
  department_name: string | null;
}

export interface AuthenticatedUser {
  id: string;
  email: string;
  full_name: string;
  phone: string | null;
  preferred_language: string;
  is_demo_account: boolean;
  roles: UserRoleAssignment[];
  role_codes: RoleCode[];
  permissions: string[];
  auth_source: 'supabase' | 'supabase_es256' | 'supabase_hs256_legacy' | 'demo_local';
}

export interface DemoAccountOption {
  email: string;
  full_name: string;
  role_code: RoleCode;
  role_label: string;
  scope_label: string;
  description: string;
}

export interface DemoAdminInfo {
  enabled: boolean;
  email: string;
  password: string;
  role_code: RoleCode;
  account_type: string;
  warning: string;
}

export interface DemoCitizenInfo {
  enabled: boolean;
  email: string;
  password: string;
  role_code: RoleCode;
  account_type: string;
  warning: string;
}
