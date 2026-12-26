export interface GovernmentLevel {
  id: string;
  code: string;
  name_en: string;
  name_ta: string | null;
  tier_order: number;
}

export interface IssueCategory {
  id: string;
  code: string;
  name_en: string;
  name_ta: string | null;
  description_en: string | null;
  base_severity: number;
  default_sla_hours: number;
  icon_key: string | null;
}

export interface AdministrativeRegion {
  id: string;
  parent_region_id: string | null;
  region_type: string;
  code: string;
  name_en: string;
  name_ta: string | null;
  is_pilot_region: boolean;
  is_simulated: boolean;
}

export interface DepartmentSummary {
  id: string;
  code: string;
  name_en: string;
  name_ta: string | null;
  government_level_code: string;
  government_level_name: string;
  region_name: string;
  sla_target_hours: number;
  is_simulated: boolean;
}

export interface PublicProject {
  id: string;
  project_code: string;
  title_en: string;
  description: string;
  region_name: string;
  department_name: string | null;
  status: string;
  estimated_budget_inr: number | null;
  source_name: string;
  source_type: string;
  last_updated_at: string;
}
