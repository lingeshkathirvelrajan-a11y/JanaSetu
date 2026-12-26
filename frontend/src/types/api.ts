export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: unknown;
  };
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  timestamp: string;
  integrations: {
    database_configured: boolean;
    supabase_auth_configured: boolean;
    supabase_es256_jwks_configured?: boolean;
    supabase_legacy_hs256_configured?: boolean;
    demo_auth_enabled: boolean;
  };
  disclaimer: string;
}
