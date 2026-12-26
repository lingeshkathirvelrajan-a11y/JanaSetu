import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  Check,
  Copy,
  Eye,
  EyeOff,
  FlaskConical,
  KeyRound,
  ShieldCheck,
  UserCog,
} from 'lucide-react';
import { Card, CardContent, CardHeader } from '../components/Card';
import { Button } from '../components/Button';
import { Badge } from '../components/Badge';
import { ErrorBanner } from '../components/FeedbackStates';
import { AuthFlowError, useAuth } from '../features/auth/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';
import {
  fetchDemoAccounts,
  fetchDemoAdminInfo,
  fetchDemoCitizenInfo,
} from '../services/authService';
import type {
  DemoAccountOption,
  DemoAdminInfo,
  DemoCitizenInfo,
  RoleCode,
} from '../types/auth';
import { APP_CONFIG } from '../utils/constants';

const ADMIN_ROLES: RoleCode[] = ['platform_admin', 'district_admin', 'state_admin', 'central_admin'];

function defaultRouteForRoles(roles: RoleCode[]): string {
  if (roles.some((r) => ADMIN_ROLES.includes(r))) {
    return '/admin';
  }
  if (roles.some((r) => ['dept_operator', 'dept_supervisor'].includes(r))) {
    return '/gov';
  }
  return '/citizen';
}

async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // Fall through to legacy textarea copy fallback for HTTP dev contexts.
  }
  try {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.setAttribute('readonly', '');
    textarea.style.position = 'fixed';
    textarea.style.left = '-9999px';
    document.body.appendChild(textarea);
    textarea.select();
    const ok = document.execCommand('copy');
    document.body.removeChild(textarea);
    return ok;
  } catch {
    return false;
  }
}

export const LoginPage: React.FC = () => {
  const {
    signInWithSupabase,
    signInWithDemoAccount,
    signInWithDemoAdmin,
    signInWithDemoCitizen,
    signOut,
    isSupabaseConfigured,
  } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();
  const location = useLocation();
  const fromPath = (location.state as { from?: string } | null)?.from;

  const [loginMode, setLoginMode] = useState<'standard' | 'admin'>('standard');

  // Standard Supabase Auth form state
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');

  // Dedicated Admin Login form state
  const [adminEmail, setAdminEmail] = useState('');
  const [adminPassword, setAdminPassword] = useState('');
  const [showAdminPassword, setShowAdminPassword] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(null);

  // Dev-only demo accounts & demo admin credentials (fetched from backend — never hardcoded in frontend bundle)
  const [demoAccounts, setDemoAccounts] = useState<DemoAccountOption[]>([]);
  const [demoLoading, setDemoLoading] = useState(APP_CONFIG.demoMode);
  const [demoError, setDemoError] = useState<string | null>(null);
  const [demoAdminInfo, setDemoAdminInfo] = useState<DemoAdminInfo | null>(null);
  const [demoCitizenInfo, setDemoCitizenInfo] = useState<DemoCitizenInfo | null>(null);

  // Copy & fill UI feedback
  const [copiedField, setCopiedField] = useState<
    'email' | 'password' | 'citizen_email' | 'citizen_password' | null
  >(null);
  const [showDemoPassword, setShowDemoPassword] = useState(true);
  const [showCitizenDemoPassword, setShowCitizenDemoPassword] = useState(true);
  const [fillNotice, setFillNotice] = useState<string | null>(null);
  const [citizenDemoError, setCitizenDemoError] = useState<string | null>(null);

  useEffect(() => {
    if (!APP_CONFIG.demoMode) {
      setDemoLoading(false);
      return;
    }

    fetchDemoAccounts()
      .then((items) => {
        setDemoAccounts(items);
        setDemoError(null);
      })
      .catch(() => {
        setDemoAccounts([]);
        setDemoError('Dev demo accounts are disabled or the backend API is offline.');
      })
      .finally(() => setDemoLoading(false));

    fetchDemoAdminInfo()
      .then((info) => {
        if (info.enabled) {
          setDemoAdminInfo(info);
        }
      })
      .catch(() => {
        setDemoAdminInfo(null);
      });

    fetchDemoCitizenInfo()
      .then((info) => {
        if (info.enabled) {
          setDemoCitizenInfo(info);
        }
      })
      .catch(() => {
        setDemoCitizenInfo(null);
      });
  }, []);

  const handleStandardSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setCitizenDemoError(null);
    setSubmitting(true);
    const trimmedEmail = email.trim();
    const lowerEmail = trimmedEmail.toLowerCase();
    try {
      // Route configured local-dev demo credentials to their backend verifier
      // instead of sending them to Supabase Auth (prevents misleading "Invalid login credentials").
      if (APP_CONFIG.demoMode && demoAdminInfo?.enabled && lowerEmail === demoAdminInfo.email.toLowerCase()) {
        const signedInUser = await signInWithDemoAdmin(trimmedEmail, password);
        navigate(fromPath || '/admin', { replace: true });
        return void signedInUser;
      }
      if (
        APP_CONFIG.demoMode &&
        demoCitizenInfo?.enabled &&
        lowerEmail === demoCitizenInfo.email.toLowerCase()
      ) {
        const signedInUser = await signInWithDemoCitizen(trimmedEmail, password);
        navigate(fromPath || defaultRouteForRoles(signedInUser.role_codes), { replace: true });
        return;
      }

      const signedInUser = await signInWithSupabase(trimmedEmail, password);
      navigate(fromPath || defaultRouteForRoles(signedInUser.role_codes), { replace: true });
    } catch (err: unknown) {
      if (err instanceof AuthFlowError) {
        const titleMap = {
          auth: t('auth.signInFailed'),
          sync: t('auth.syncFailed'),
          profile: t('auth.profileFailed'),
        } as const;
        setError({ title: titleMap[err.stage], message: err.message });
      } else {
        setError({
          title: t('auth.signInFailed'),
          message: err instanceof Error ? err.message : 'Unable to sign in.',
        });
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleAdminSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setFillNotice(null);
    setSubmitting(true);
    try {
      let signedInUser;
      const trimmedAdminEmail = adminEmail.trim();
      const shouldTryDemoAdmin =
        APP_CONFIG.demoMode &&
        (Boolean(demoAdminInfo?.enabled) || trimmedAdminEmail.toLowerCase() === 'admin@janasetu.demo');

      if (shouldTryDemoAdmin) {
        try {
          signedInUser = await signInWithDemoAdmin(trimmedAdminEmail, adminPassword);
        } catch (demoErr: unknown) {
          // Only fall back to Supabase if demo-admin endpoint itself is disabled (404).
          // On 401 invalid password, surface the accurate backend message directly.
          const isDemoDisabled =
            demoErr instanceof Error && /disabled in this environment/i.test(demoErr.message);
          if (!isDemoDisabled || demoAdminInfo?.enabled) {
            throw demoErr;
          }
          signedInUser = await signInWithSupabase(trimmedAdminEmail, adminPassword);
        }
      } else {
        signedInUser = await signInWithSupabase(trimmedAdminEmail, adminPassword);
      }

      if (!signedInUser.role_codes.some((r) => ADMIN_ROLES.includes(r))) {
        await signOut();
        setError({
          title: t('auth.signInFailed'),
          message: t('auth.adminPermissionDenied'),
        });
        return;
      }

      const target =
        fromPath && (fromPath.startsWith('/admin') || fromPath.startsWith('/gov') || fromPath.startsWith('/notifications'))
          ? fromPath
          : '/admin';
      navigate(target, { replace: true });
    } catch (err: unknown) {
      if (err instanceof AuthFlowError) {
        const titleMap = {
          auth: t('auth.signInFailed'),
          sync: t('auth.syncFailed'),
          profile: t('auth.profileFailed'),
        } as const;
        setError({ title: titleMap[err.stage], message: err.message });
      } else {
        setError({
          title: t('auth.signInFailed'),
          message: err instanceof Error ? err.message : 'Invalid administrator email or password.',
        });
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleDemoLogin = async (accountEmail: string) => {
    setError(null);
    setSubmitting(true);
    try {
      const signedInUser = await signInWithDemoAccount(accountEmail);
      navigate(fromPath || defaultRouteForRoles(signedInUser.role_codes), { replace: true });
    } catch (err: unknown) {
      setError({
        title: 'Demo sign-in failed',
        message: err instanceof Error ? err.message : 'Demo sign-in failed.',
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCopy = async (
    field: 'email' | 'password' | 'citizen_email' | 'citizen_password',
    value: string
  ) => {
    const ok = await copyToClipboard(value);
    if (ok) {
      setCopiedField(field);
      window.setTimeout(() => {
        setCopiedField((prev) => (prev === field ? null : prev));
      }, 2000);
    }
  };

  const handleCitizenDemoSignIn = async () => {
    if (!demoCitizenInfo) return;
    setError(null);
    setCitizenDemoError(null);
    setSubmitting(true);
    try {
      const signedInUser = await signInWithDemoCitizen(
        demoCitizenInfo.email,
        demoCitizenInfo.password
      );
      if (!signedInUser.role_codes.includes('citizen')) {
        await signOut();
        setCitizenDemoError('Demo citizen account does not hold the required citizen role.');
        return;
      }
      navigate('/citizen', { replace: true });
    } catch (err: unknown) {
      setCitizenDemoError(
        err instanceof Error ? err.message : 'Unable to sign in with Citizen Demo account.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleFillDemoAdmin = () => {
    if (!demoAdminInfo) return;
    setError(null);
    setLoginMode('admin');
    setAdminEmail(demoAdminInfo.email);
    setAdminPassword(demoAdminInfo.password);
    setFillNotice(t('auth.demoCredentialsFilled'));
  };

  return (
    <div className={APP_CONFIG.demoMode ? 'max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10' : 'max-w-md mx-auto px-4 sm:px-6 py-10'}>
      <div className={APP_CONFIG.demoMode ? 'grid grid-cols-1 lg:grid-cols-12 gap-6 items-start' : 'space-y-5'}>
        {/* Left Column: Sign-In & Admin Login Card + Demo Admin Access */}
        <div className={APP_CONFIG.demoMode ? 'lg:col-span-5 space-y-5' : 'space-y-5'}>
          <Card>
            <CardHeader>
              <div
                role="tablist"
                aria-label="Sign-in mode"
                className="grid grid-cols-2 gap-1 rounded-lg bg-navy-50 p-1 mb-4"
              >
                <button
                  type="button"
                  role="tab"
                  aria-selected={loginMode === 'standard'}
                  onClick={() => {
                    setLoginMode('standard');
                    setError(null);
                    setFillNotice(null);
                  }}
                  className={`flex items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 ${
                    loginMode === 'standard'
                      ? 'bg-white text-navy-900 shadow-sm'
                      : 'text-navy-600 hover:text-navy-900'
                  }`}
                >
                  <KeyRound className="w-3.5 h-3.5" aria-hidden="true" />
                  {t('auth.standardLoginTab')}
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={loginMode === 'admin'}
                  onClick={() => {
                    setLoginMode('admin');
                    setError(null);
                  }}
                  className={`flex items-center justify-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 ${
                    loginMode === 'admin'
                      ? 'bg-white text-navy-900 shadow-sm'
                      : 'text-navy-600 hover:text-navy-900'
                  }`}
                >
                  <UserCog className="w-3.5 h-3.5" aria-hidden="true" />
                  {t('auth.adminLoginTab')}
                </button>
              </div>

              {loginMode === 'standard' ? (
                <>
                  <div className="flex items-center gap-2">
                    <KeyRound className="w-4 h-4 text-navy-700" aria-hidden="true" />
                    <h1 className="text-lg font-bold text-navy-900">{t('auth.signInTitle')}</h1>
                  </div>
                  <p className="text-xs text-navy-500 mt-1">{t('auth.signInSubtitle')}</p>
                </>
              ) : (
                <>
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <UserCog className="w-4 h-4 text-civicteal-700" aria-hidden="true" />
                      <h1 className="text-lg font-bold text-navy-900">
                        {t('auth.adminSignInTitle')}
                      </h1>
                    </div>
                    <Badge tone="teal">RBAC</Badge>
                  </div>
                  <p className="text-xs text-navy-500 mt-1">{t('auth.adminSignInSubtitle')}</p>
                </>
              )}
            </CardHeader>

            <CardContent>
              {loginMode === 'standard' && !isSupabaseConfigured && (
                <div className="mb-4 rounded-lg border border-saffron-200 bg-saffron-50 px-3 py-2.5 text-xs text-saffron-700">
                  <strong>Supabase Auth not connected yet.</strong> Add{' '}
                  <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code> in{' '}
                  <code>frontend/.env</code> for live sign-in, or use a simulated prototype role on
                  the right (development only).
                </div>
              )}

              {fillNotice && loginMode === 'admin' && (
                <div
                  role="status"
                  aria-live="polite"
                  className="mb-4 rounded-lg border border-civicteal-200 bg-civicteal-50 px-3 py-2 text-xs text-civicteal-800"
                >
                  {fillNotice}
                </div>
              )}

              {error && (
                <div className="mb-4">
                  <ErrorBanner title={error.title} message={error.message} />
                </div>
              )}

              {loginMode === 'standard' ? (
                <form onSubmit={handleStandardSubmit} className="space-y-4">
                  <div>
                    <label
                      htmlFor="login-email"
                      className="block text-xs font-medium text-navy-700 mb-1"
                    >
                      {t('auth.email')}
                    </label>
                    <input
                      id="login-email"
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="login-password"
                      className="block text-xs font-medium text-navy-700 mb-1"
                    >
                      {t('auth.password')}
                    </label>
                    <input
                      id="login-password"
                      type="password"
                      required
                      minLength={6}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                    />
                  </div>

                  <Button type="submit" variant="primary" fullWidth disabled={submitting}>
                    {submitting ? t('auth.signingIn') : t('auth.signInWithSupabase')}
                  </Button>
                </form>
              ) : (
                <form onSubmit={handleAdminSubmit} className="space-y-4">
                  <div>
                    <label
                      htmlFor="admin-login-email"
                      className="block text-xs font-medium text-navy-700 mb-1"
                    >
                      {t('auth.email')}
                    </label>
                    <input
                      id="admin-login-email"
                      type="email"
                      required
                      autoComplete="username"
                      value={adminEmail}
                      onChange={(e) => setAdminEmail(e.target.value)}
                      placeholder="admin@example.com"
                      className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="admin-login-password"
                      className="block text-xs font-medium text-navy-700 mb-1"
                    >
                      {t('auth.password')}
                    </label>
                    <div className="relative">
                      <input
                        id="admin-login-password"
                        type={showAdminPassword ? 'text' : 'password'}
                        required
                        minLength={6}
                        autoComplete="current-password"
                        value={adminPassword}
                        onChange={(e) => setAdminPassword(e.target.value)}
                        placeholder="••••••••"
                        className="w-full rounded-lg border border-navy-200 pl-3 pr-10 py-2 text-sm text-navy-900 focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
                      />
                      <button
                        type="button"
                        aria-label={showAdminPassword ? t('auth.hidePassword') : t('auth.showPassword')}
                        onClick={() => setShowAdminPassword((prev) => !prev)}
                        className="absolute inset-y-0 right-0 flex items-center px-3 text-navy-500 hover:text-navy-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 rounded-r-lg"
                      >
                        {showAdminPassword ? (
                          <EyeOff className="w-4 h-4" aria-hidden="true" />
                        ) : (
                          <Eye className="w-4 h-4" aria-hidden="true" />
                        )}
                      </button>
                    </div>
                  </div>

                  <Button type="submit" variant="primary" fullWidth disabled={submitting}>
                    {submitting ? t('auth.signingIn') : t('auth.signInAsAdmin')}
                  </Button>
                </form>
              )}

              <p className="text-xs text-navy-600 mt-5 text-center">
                {t('auth.newResident')}{' '}
                <Link to="/register" className="font-semibold text-saffron-600 hover:underline">
                  {t('auth.createCitizenAccount')}
                </Link>
              </p>
            </CardContent>
          </Card>

          {/* Dev-Only Demo Admin Access Section (loaded from backend; absent in production) */}
          {APP_CONFIG.demoMode && demoAdminInfo?.enabled && (
            <Card className="border-civicteal-200 bg-civicteal-50/30">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-bold text-navy-900 flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-civicteal-700" aria-hidden="true" />
                    {t('auth.demoAdminAccessTitle')}
                  </h2>
                  <Badge tone="saffron">Dev Only</Badge>
                </div>
                <p className="text-[11px] text-navy-600 mt-1">
                  {demoAdminInfo.warning}
                </p>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-md border border-navy-100 bg-white px-2.5 py-2">
                    <span className="block text-[10px] uppercase tracking-wider text-navy-500">
                      {t('auth.roleLabel')}
                    </span>
                    <span className="font-mono font-semibold text-navy-900">
                      {demoAdminInfo.role_code}
                    </span>
                  </div>
                  <div className="rounded-md border border-navy-100 bg-white px-2.5 py-2">
                    <span className="block text-[10px] uppercase tracking-wider text-navy-500">
                      {t('auth.accountType')}
                    </span>
                    <span className="font-semibold text-navy-900">
                      {demoAdminInfo.account_type}
                    </span>
                  </div>
                </div>

                <div className="rounded-md border border-navy-100 bg-white px-3 py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <span className="block text-[10px] uppercase tracking-wider text-navy-500">
                      {t('auth.email')}
                    </span>
                    <span className="font-mono text-navy-900 break-all">{demoAdminInfo.email}</span>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    aria-label={t('auth.copyEmail')}
                    onClick={() => void handleCopy('email', demoAdminInfo.email)}
                    className="shrink-0"
                  >
                    {copiedField === 'email' ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                        {t('auth.copied')}
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                        Copy
                      </>
                    )}
                  </Button>
                </div>

                <div className="rounded-md border border-navy-100 bg-white px-3 py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <span className="block text-[10px] uppercase tracking-wider text-navy-500">
                      {t('auth.password')}
                    </span>
                    <span className="font-mono text-navy-900 break-all">
                      {showDemoPassword ? demoAdminInfo.password : '••••••••••••••••'}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button
                      type="button"
                      aria-label={showDemoPassword ? t('auth.hidePassword') : t('auth.showPassword')}
                      onClick={() => setShowDemoPassword((prev) => !prev)}
                      className="p-1.5 rounded-md border border-navy-200 text-navy-600 hover:text-navy-900 hover:bg-navy-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500"
                    >
                      {showDemoPassword ? (
                        <EyeOff className="w-3.5 h-3.5" aria-hidden="true" />
                      ) : (
                        <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                    </button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      aria-label={t('auth.copyPassword')}
                      onClick={() => void handleCopy('password', demoAdminInfo.password)}
                    >
                      {copiedField === 'password' ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                          {t('auth.copied')}
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                          Copy
                        </>
                      )}
                    </Button>
                  </div>
                </div>

                <Button
                  type="button"
                  variant="accent"
                  size="sm"
                  fullWidth
                  disabled={submitting}
                  onClick={handleFillDemoAdmin}
                >
                  <UserCog className="w-3.5 h-3.5" aria-hidden="true" />
                  {t('auth.fillDemoCredentials')}
                </Button>
              </CardContent>
            </Card>
          )}
          {/* Dev-Only Citizen Demo Access Section (loaded from backend; absent in production) */}
          {APP_CONFIG.demoMode && demoCitizenInfo?.enabled && (
            <Card className="border-saffron-200 bg-saffron-50/35">
              <CardHeader>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-bold text-navy-900 flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                    {t('auth.demoCitizenAccessTitle')}
                  </h2>
                  <Badge tone="saffron">Dev Only</Badge>
                </div>
                <p className="text-[11px] text-navy-600 mt-1">
                  {demoCitizenInfo.warning}
                </p>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                {citizenDemoError && (
                  <ErrorBanner title={t('auth.signInFailed')} message={citizenDemoError} />
                )}

                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-md border border-navy-100 bg-white px-2.5 py-2">
                    <span className="block text-[10px] uppercase tracking-wider text-navy-500">
                      {t('auth.accountType')}
                    </span>
                    <span className="font-semibold text-navy-900">
                      {demoCitizenInfo.account_type}
                    </span>
                  </div>
                  <div className="rounded-md border border-navy-100 bg-white px-2.5 py-2">
                    <span className="block text-[10px] uppercase tracking-wider text-navy-500">
                      {t('auth.roleLabel')}
                    </span>
                    <span className="font-mono font-semibold text-navy-900">
                      {demoCitizenInfo.role_code}
                    </span>
                  </div>
                </div>

                <div className="rounded-md border border-navy-100 bg-white px-3 py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <span className="block text-[10px] uppercase tracking-wider text-navy-500">
                      {t('auth.email')}
                    </span>
                    <span className="font-mono text-navy-900 break-all">
                      {demoCitizenInfo.email}
                    </span>
                  </div>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    aria-label="Copy citizen email"
                    onClick={() => void handleCopy('citizen_email', demoCitizenInfo.email)}
                    className="shrink-0"
                  >
                    {copiedField === 'citizen_email' ? (
                      <>
                        <Check className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                        {t('auth.copied')}
                      </>
                    ) : (
                      <>
                        <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                        Copy
                      </>
                    )}
                  </Button>
                </div>

                <div className="rounded-md border border-navy-100 bg-white px-3 py-2 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <span className="block text-[10px] uppercase tracking-wider text-navy-500">
                      {t('auth.password')}
                    </span>
                    <span className="font-mono text-navy-900 break-all">
                      {showCitizenDemoPassword ? demoCitizenInfo.password : '••••••••••••••••'}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5 shrink-0">
                    <button
                      type="button"
                      aria-label={
                        showCitizenDemoPassword ? 'Hide citizen password' : 'Show citizen password'
                      }
                      onClick={() => setShowCitizenDemoPassword((prev) => !prev)}
                      className="p-1.5 rounded-md border border-navy-200 text-navy-600 hover:text-navy-900 hover:bg-navy-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500"
                    >
                      {showCitizenDemoPassword ? (
                        <EyeOff className="w-3.5 h-3.5" aria-hidden="true" />
                      ) : (
                        <Eye className="w-3.5 h-3.5" aria-hidden="true" />
                      )}
                    </button>
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      aria-label="Copy citizen password"
                      onClick={() => void handleCopy('citizen_password', demoCitizenInfo.password)}
                    >
                      {copiedField === 'citizen_password' ? (
                        <>
                          <Check className="w-3.5 h-3.5 text-civicteal-700" aria-hidden="true" />
                          {t('auth.copied')}
                        </>
                      ) : (
                        <>
                          <Copy className="w-3.5 h-3.5" aria-hidden="true" />
                          Copy
                        </>
                      )}
                    </Button>
                  </div>
                </div>

                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  fullWidth
                  disabled={submitting}
                  onClick={() => void handleCitizenDemoSignIn()}
                >
                  {submitting ? t('auth.signingIn') : t('auth.signInAsDemoCitizen')}
                </Button>
              </CardContent>
            </Card>
          )}
        </div>

        {/* Right Column: Simulated Prototype Demo Accounts Helper (Dev Only) */}
        {APP_CONFIG.demoMode && (
          <Card className="lg:col-span-7">
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <FlaskConical className="w-4 h-4 text-saffron-600" aria-hidden="true" />
                  <h2 className="text-base font-bold text-navy-900">
                    {t('auth.demoAccountsTitle')}
                  </h2>
                </div>
                <Badge tone="saffron">NOT Real Gov Accounts</Badge>
              </div>
              <p className="text-xs text-navy-600 mt-1 leading-relaxed">
                For local testing and academic demonstrations, these buttons request a real signed
                development HS256 JWT from FastAPI (disabled automatically in production). Every
                protected route still enforces backend RBAC.
              </p>
            </CardHeader>
            <CardContent>
              {demoLoading && (
                <p className="text-sm text-navy-500 py-4">Loading simulated demo roles...</p>
              )}
              {demoError && <p className="text-sm text-navy-600 py-2">{demoError}</p>}

              {!demoLoading && demoAccounts.length > 0 && (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {demoAccounts.map((acc) => (
                    <div
                      key={acc.email}
                      className="rounded-lg border border-navy-100 bg-navy-50/40 p-3.5 flex flex-col justify-between"
                    >
                      <div>
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="text-xs font-bold text-navy-900">{acc.role_label}</span>
                          <ShieldCheck
                            className="w-3.5 h-3.5 text-civicteal-600 shrink-0"
                            aria-hidden="true"
                          />
                        </div>
                        <p className="text-xs font-medium text-navy-700">{acc.full_name}</p>
                        <p className="text-[11px] font-mono text-navy-500 mt-0.5 truncate">
                          {acc.email}
                        </p>
                        <p className="text-[11px] text-navy-600 mt-1.5">{acc.scope_label}</p>
                      </div>
                      <Button
                        variant="outline"
                        size="sm"
                        fullWidth
                        disabled={submitting}
                        className="mt-3"
                        onClick={() => handleDemoLogin(acc.email)}
                      >
                        Enter as {acc.role_code}
                      </Button>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
};
