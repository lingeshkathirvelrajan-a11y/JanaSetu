import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { ApiClientError, registerAccessTokenGetter } from '../../services/api';
import {
  fetchCurrentUser,
  requestDemoAdminLogin,
  requestDemoCitizenLogin,
  requestDemoLogin,
  syncUserProfile,
} from '../../services/authService';
import { isSupabaseConfigured, supabase } from '../../services/supabase';
import type { AuthenticatedUser, RoleCode } from '../../types/auth';

const DEMO_TOKEN_STORAGE_KEY = 'janasetu_demo_jwt_dev_only';

export type AuthFailureStage = 'auth' | 'sync' | 'profile';

export class AuthFlowError extends Error {
  stage: AuthFailureStage;

  constructor(stage: AuthFailureStage, message: string) {
    super(message);
    this.name = 'AuthFlowError';
    this.stage = stage;
  }
}

function toFriendlyAuthError(stage: AuthFailureStage, err: unknown): AuthFlowError {
  if (err instanceof AuthFlowError) return err;
  if (err instanceof ApiClientError) {
    if (err.code === 'AUTH_PROVIDER_UNAVAILABLE') {
      return new AuthFlowError(
        stage,
        'Authentication signing keys are temporarily unavailable. Please try again shortly.'
      );
    }
    if (err.code === 'TOKEN_EXPIRED') {
      return new AuthFlowError(stage, 'Your session has expired. Please sign in again.');
    }
    return new AuthFlowError(stage, err.message);
  }
  if (err instanceof TypeError) {
    return new AuthFlowError(
      stage,
      'Could not reach the JanaSetu backend server. Ensure the FastAPI server is running on port 8000.'
    );
  }
  return new AuthFlowError(
    stage,
    err instanceof Error ? err.message : 'Unable to complete authentication.'
  );
}

interface AuthContextValue {
  user: AuthenticatedUser | null;
  token: string | null;
  loading: boolean;
  isAuthenticated: boolean;
  isSupabaseConfigured: boolean;
  signInWithSupabase: (email: string, password: string) => Promise<AuthenticatedUser>;
  signUpWithSupabase: (email: string, password: string, fullName: string) => Promise<string>;
  signInWithDemoAccount: (email: string) => Promise<AuthenticatedUser>;
  signInWithDemoAdmin: (email: string, password: string) => Promise<AuthenticatedUser>;
  signInWithDemoCitizen: (email: string, password: string) => Promise<AuthenticatedUser>;
  signOut: () => Promise<void>;
  refreshProfile: () => Promise<void>;
  hasAnyRole: (roles: RoleCode[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  // Deduplicate concurrent sync-profile -> /me calls (e.g. signIn + onAuthStateChange).
  const inFlightSyncRef = useRef<{ token: string; promise: Promise<AuthenticatedUser> } | null>(null);

  useEffect(() => {
    registerAccessTokenGetter(() => token);
  }, [token]);

  const hydrateUserFromBackend = useCallback(async (activeToken: string) => {
    registerAccessTokenGetter(() => activeToken);
    try {
      const profile = await fetchCurrentUser(activeToken);
      setToken(activeToken);
      setUser(profile);
      return profile;
    } catch (err: unknown) {
      throw toFriendlyAuthError('profile', err);
    }
  }, []);

  /**
   * Required Supabase Auth -> Backend synchronization flow:
   * 1. POST /api/v1/auth/sync-profile (Bearer <Supabase ES256 access token>)
   * 2. GET  /api/v1/me               (same Bearer token)
   * 3. Update React auth state only after both succeed.
   */
  const syncAndLoadSupabaseUser = useCallback(
    async (accessToken: string, fullName?: string): Promise<AuthenticatedUser> => {
      if (inFlightSyncRef.current && inFlightSyncRef.current.token === accessToken) {
        return inFlightSyncRef.current.promise;
      }

      const task = (async () => {
        try {
          await syncUserProfile(fullName ? { full_name: fullName } : {}, accessToken);
        } catch (err: unknown) {
          throw toFriendlyAuthError('sync', err);
        }

        let profile: AuthenticatedUser;
        try {
          profile = await fetchCurrentUser(accessToken);
        } catch (err: unknown) {
          throw toFriendlyAuthError('profile', err);
        }

        registerAccessTokenGetter(() => accessToken);
        setToken(accessToken);
        setUser(profile);
        return profile;
      })();

      inFlightSyncRef.current = { token: accessToken, promise: task };
      try {
        return await task;
      } finally {
        if (inFlightSyncRef.current?.promise === task) {
          inFlightSyncRef.current = null;
        }
      }
    },
    []
  );

  useEffect(() => {
    let mounted = true;

    async function initSession() {
      try {
        if (supabase) {
          const { data } = await supabase.auth.getSession();
          const sessionToken = data.session?.access_token ?? null;
          if (sessionToken && mounted) {
            await syncAndLoadSupabaseUser(sessionToken);
            return;
          }
        }

        // Dev-only demo token restoration (separate from Supabase Auth; backend verifies signature).
        const savedDemoToken = sessionStorage.getItem(DEMO_TOKEN_STORAGE_KEY);
        if (savedDemoToken && mounted) {
          await hydrateUserFromBackend(savedDemoToken);
        }
      } catch {
        // Stale or invalid session token — clear cleanly without breaking public views.
        sessionStorage.removeItem(DEMO_TOKEN_STORAGE_KEY);
        if (mounted) {
          setToken(null);
          setUser(null);
        }
      } finally {
        if (mounted) setLoading(false);
      }
    }

    initSession();

    const subscription = supabase?.auth.onAuthStateChange(
      (_event: string, session: { access_token?: string } | null) => {
        const nextToken = session?.access_token ?? null;
        if (!nextToken) {
          if (!sessionStorage.getItem(DEMO_TOKEN_STORAGE_KEY)) {
            setToken(null);
            setUser(null);
          }
          return;
        }
        syncAndLoadSupabaseUser(nextToken).catch(() => {
          setToken(null);
          setUser(null);
        });
      }
    );

    return () => {
      mounted = false;
      subscription?.data.subscription.unsubscribe();
    };
  }, [hydrateUserFromBackend, syncAndLoadSupabaseUser]);

  const signInWithSupabase = useCallback(
    async (email: string, password: string) => {
      if (!supabase) {
        throw new AuthFlowError(
          'auth',
          'Supabase Auth is not configured in this environment. Add VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to frontend/.env, or use a clearly labelled simulated demo role below.'
        );
      }
      sessionStorage.removeItem(DEMO_TOKEN_STORAGE_KEY);
      const { data, error } = await supabase.auth.signInWithPassword({ email, password });
      if (error || !data.session?.access_token) {
        throw new AuthFlowError(
          'auth',
          error?.message || 'Sign-in failed. Please verify your email and password.'
        );
      }
      return await syncAndLoadSupabaseUser(data.session.access_token);
    },
    [syncAndLoadSupabaseUser]
  );

  const signUpWithSupabase = useCallback(
    async (email: string, password: string, fullName: string) => {
      if (!supabase) {
        throw new AuthFlowError(
          'auth',
          'Supabase Auth is not configured yet. Registration requires live Supabase credentials in frontend/.env.'
        );
      }
      const { data, error } = await supabase.auth.signUp({
        email,
        password,
        options: { data: { full_name: fullName } },
      });
      if (error) {
        throw new AuthFlowError('auth', error.message || 'Unable to create account.');
      }
      if (data.session?.access_token) {
        await syncAndLoadSupabaseUser(data.session.access_token, fullName);
        return 'Account created and signed in.';
      }
      return 'Registration submitted. Please check your email inbox to confirm your account before signing in.';
    },
    [syncAndLoadSupabaseUser]
  );

  const signInWithDemoAccount = useCallback(async (email: string) => {
    const res = await requestDemoLogin(email);
    sessionStorage.setItem(DEMO_TOKEN_STORAGE_KEY, res.access_token);
    registerAccessTokenGetter(() => res.access_token);
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  }, []);

  const signInWithDemoAdmin = useCallback(async (email: string, password: string) => {
    const res = await requestDemoAdminLogin(email, password);
    sessionStorage.setItem(DEMO_TOKEN_STORAGE_KEY, res.access_token);
    registerAccessTokenGetter(() => res.access_token);
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  }, []);

  const signInWithDemoCitizen = useCallback(async (email: string, password: string) => {
    const res = await requestDemoCitizenLogin(email, password);
    sessionStorage.setItem(DEMO_TOKEN_STORAGE_KEY, res.access_token);
    registerAccessTokenGetter(() => res.access_token);
    setToken(res.access_token);
    setUser(res.user);
    return res.user;
  }, []);

  const signOut = useCallback(async () => {
    sessionStorage.removeItem(DEMO_TOKEN_STORAGE_KEY);
    if (supabase) {
      await supabase.auth.signOut().catch(() => {});
    }
    registerAccessTokenGetter(() => null);
    setToken(null);
    setUser(null);
  }, []);

  const refreshProfile = useCallback(async () => {
    if (!token) return;
    const profile = await fetchCurrentUser(token);
    setUser(profile);
  }, [token]);

  const hasAnyRole = useCallback(
    (roles: RoleCode[]) => {
      if (!user) return false;
      return roles.some((role) => user.role_codes.includes(role));
    },
    [user]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        isAuthenticated: Boolean(user && token),
        isSupabaseConfigured,
        signInWithSupabase,
        signUpWithSupabase,
        signInWithDemoAccount,
        signInWithDemoAdmin,
        signInWithDemoCitizen,
        signOut,
        refreshProfile,
        hasAnyRole,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside <AuthProvider>.');
  }
  return ctx;
}
