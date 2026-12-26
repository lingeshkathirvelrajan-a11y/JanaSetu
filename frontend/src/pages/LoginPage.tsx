import React, { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { KeyRound, ShieldCheck, FlaskConical } from 'lucide-react';
import { Card, CardContent, CardHeader } from '../components/Card';
import { Button } from '../components/Button';
import { Badge } from '../components/Badge';
import { ErrorBanner } from '../components/FeedbackStates';
import { AuthFlowError, useAuth } from '../features/auth/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';
import { fetchDemoAccounts } from '../services/authService';
import type { DemoAccountOption, RoleCode } from '../types/auth';

function defaultRouteForRoles(roles: RoleCode[]): string {
  if (roles.some((r) => ['platform_admin', 'district_admin', 'state_admin', 'central_admin'].includes(r))) {
    return '/admin';
  }
  if (roles.some((r) => ['dept_operator', 'dept_supervisor'].includes(r))) {
    return '/gov';
  }
  return '/citizen';
}

export const LoginPage: React.FC = () => {
  const { signInWithSupabase, signInWithDemoAccount, isSupabaseConfigured } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();
  const location = useLocation();
  const fromPath = (location.state as { from?: string } | null)?.from;

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<{ title: string; message: string } | null>(null);

  const [demoAccounts, setDemoAccounts] = useState<DemoAccountOption[]>([]);
  const [demoLoading, setDemoLoading] = useState(true);
  const [demoError, setDemoError] = useState<string | null>(null);

  useEffect(() => {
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
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await signInWithSupabase(email.trim(), password);
      navigate(fromPath || '/citizen', { replace: true });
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

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Standard Supabase Auth Form */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <div className="flex items-center gap-2">
              <KeyRound className="w-4 h-4 text-navy-700" aria-hidden="true" />
              <h1 className="text-lg font-bold text-navy-900">{t('auth.signInTitle')}</h1>
            </div>
            <p className="text-xs text-navy-500 mt-1">
              {t('auth.signInSubtitle')}
            </p>
          </CardHeader>
          <CardContent>
            {!isSupabaseConfigured && (
              <div className="mb-4 rounded-lg border border-saffron-200 bg-saffron-50 px-3 py-2.5 text-xs text-saffron-700">
                <strong>Supabase Auth not connected yet.</strong> Add{' '}
                <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_ANON_KEY</code> in{' '}
                <code>frontend/.env</code> for live sign-in, or use a simulated prototype role on
                the right (development only).
              </div>
            )}

            {error && (
              <div className="mb-4">
                <ErrorBanner title={error.title} message={error.message} />
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label htmlFor="login-email" className="block text-xs font-medium text-navy-700 mb-1">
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

            <p className="text-xs text-navy-600 mt-5 text-center">
              {t('auth.newResident')}{' '}
              <Link to="/register" className="font-semibold text-saffron-600 hover:underline">
                {t('auth.createCitizenAccount')}
              </Link>
            </p>
          </CardContent>
        </Card>

        {/* Simulated Prototype Demo Accounts Helper */}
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
                        <ShieldCheck className="w-3.5 h-3.5 text-civicteal-600 shrink-0" aria-hidden="true" />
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
      </div>
    </div>
  );
};
