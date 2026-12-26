import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { UserPlus } from 'lucide-react';
import { Card, CardContent, CardHeader } from '../components/Card';
import { Button } from '../components/Button';
import { ErrorBanner } from '../components/FeedbackStates';
import { useAuth } from '../features/auth/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';

export const RegisterPage: React.FC = () => {
  const { signUpWithSupabase, isSupabaseConfigured } = useAuth();
  const { t } = useLanguage();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccessMsg(null);
    setSubmitting(true);
    try {
      const msg = await signUpWithSupabase(email.trim(), password, fullName.trim());
      setSuccessMsg(msg);
      if (msg.toLowerCase().includes('signed in')) {
        navigate('/citizen', { replace: true });
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to register account.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="max-w-md mx-auto px-4 py-12">
      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <UserPlus className="w-4 h-4 text-civicteal-600" aria-hidden="true" />
            <h1 className="text-lg font-bold text-navy-900">{t('auth.registerTitle')}</h1>
          </div>
          <p className="text-xs text-navy-500 mt-1">
            Self-registration strictly assigns the <code>citizen</code> role only. Government roles
            cannot be self-assigned.
          </p>
        </CardHeader>
        <CardContent>
          {!isSupabaseConfigured && (
            <div className="mb-4 rounded-lg border border-saffron-200 bg-saffron-50 px-3 py-2.5 text-xs text-saffron-700">
              Live registration requires Supabase credentials in <code>frontend/.env</code>. You can
              explore the prototype immediately using a simulated demo role on the{' '}
              <Link to="/login" className="underline font-semibold">
                Sign in page
              </Link>
              .
            </div>
          )}

          {error && (
            <div className="mb-4">
              <ErrorBanner title={t('auth.registrationError')} message={error} />
            </div>
          )}

          {successMsg && (
            <div
              role="status"
              className="mb-4 rounded-lg border border-civicteal-100 bg-civicteal-50 px-3 py-2.5 text-xs text-civicteal-700"
            >
              {successMsg}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="reg-name" className="block text-xs font-medium text-navy-700 mb-1">
                {t('auth.fullName')}
              </label>
              <input
                id="reg-name"
                type="text"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Ananya Krishnan"
                className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
              />
            </div>

            <div>
              <label htmlFor="reg-email" className="block text-xs font-medium text-navy-700 mb-1">
                {t('auth.email')}
              </label>
              <input
                id="reg-email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="citizen@example.com"
                className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
              />
            </div>

            <div>
              <label htmlFor="reg-password" className="block text-xs font-medium text-navy-700 mb-1">
                {t('auth.password')} (min 8 characters)
              </label>
              <input
                id="reg-password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Choose a strong password"
                className="w-full rounded-lg border border-navy-200 px-3 py-2 text-sm focus:border-saffron-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-saffron-500 focus-visible:ring-offset-1"
              />
            </div>

            <Button type="submit" variant="primary" fullWidth disabled={submitting}>
              {submitting ? t('auth.creatingAccount') : t('auth.registerButton')}
            </Button>
          </form>

          <p className="text-xs text-navy-600 mt-5 text-center">
            {t('auth.alreadyRegistered')}{' '}
            <Link to="/login" className="font-semibold text-saffron-600 hover:underline">
              {t('common.signIn')}
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
};
