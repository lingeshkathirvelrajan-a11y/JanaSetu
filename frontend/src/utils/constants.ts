export const APP_CONFIG = {
  name: 'JANASETU',
  devanagari: 'जनसेतु',
  fullTitle: 'JanaSetu – Unified Citizen–Government Intelligence and Collaboration Platform',
  tagline: "People's Voice. Verified Action. Better Governance.",
  pilotRegion: 'Coimbatore, Tamil Nadu, India',
  apiBaseUrl: (import.meta.env.VITE_API_BASE_URL as string | undefined) || 'http://127.0.0.1:8000/api/v1',
  supabaseUrl: (import.meta.env.VITE_SUPABASE_URL as string | undefined) || '',
  supabaseAnonKey: (import.meta.env.VITE_SUPABASE_ANON_KEY as string | undefined) || '',
  demoMode: import.meta.env.DEV && (import.meta.env.VITE_DEMO_MODE as string | undefined) !== 'false',
} as const;

export const ROLE_LABELS: Record<string, string> = {
  public_visitor: 'Public Visitor',
  citizen: 'Registered Citizen',
  dept_operator: 'Department Operator (Simulated)',
  dept_supervisor: 'Department Supervisor (Simulated)',
  district_admin: 'District Admin (Simulated)',
  state_admin: 'State Admin (Simulated)',
  central_admin: 'Central Admin (Simulated)',
  platform_admin: 'Platform Administrator',
};
