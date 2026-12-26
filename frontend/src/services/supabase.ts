import { createClient, type SupabaseClient } from '@supabase/supabase-js';
import { APP_CONFIG } from '../utils/constants';

export const isSupabaseConfigured = Boolean(
  APP_CONFIG.supabaseUrl && APP_CONFIG.supabaseAnonKey
);

/**
 * Browser Supabase client using ONLY the public anon key.
 * Service-role keys, JWT secrets, and database URLs must NEVER exist in frontend code.
 */
export const supabase: SupabaseClient | null = isSupabaseConfigured
  ? createClient(APP_CONFIG.supabaseUrl, APP_CONFIG.supabaseAnonKey, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
      },
    })
  : null;
