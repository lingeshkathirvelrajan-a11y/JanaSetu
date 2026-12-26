import React from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Building2,
  CheckCircle2,
  Eye,
  FileSearch,
  MapPin,
  Server,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import { Badge } from '../components/Badge';
import { useHealth } from '../hooks/useHealth';
import { useLanguage } from '../contexts/LanguageContext';
import { APP_CONFIG } from '../utils/constants';

const workflowSteps = [
  {
    step: '01',
    title: 'Report with Location',
    desc: 'Citizens submit non-emergency civic issues with category, map pin, and optional photo evidence.',
    icon: MapPin,
  },
  {
    step: '02',
    title: 'Jurisdiction Routing',
    desc: 'Configurable rules route issues to local, state, or central simulated departments — never assuming one agency.',
    icon: Building2,
  },
  {
    step: '03',
    title: 'Verified Resolution',
    desc: 'After-repair evidence, SHA-256 fingerprints, metadata checks, and human supervisor review prevent silent closures.',
    icon: ShieldCheck,
  },
  {
    step: '04',
    title: 'Public Transparency',
    desc: 'Aggregated, privacy-safe statistics and department activity summaries remain open to every visitor.',
    icon: Eye,
  },
];

const modules = [
  {
    name: 'Citizen Portal',
    desc: 'Register, submit civic issues, track timelines, communicate with officials, and confirm or dispute repairs.',
    icon: Users,
    to: '/citizen',
    tone: 'navy' as const,
  },
  {
    name: 'Government Operations',
    desc: 'Department-scoped queues, operator assignment, progress updates, workload monitoring, and evidence upload.',
    icon: Building2,
    to: '/gov',
    tone: 'saffron' as const,
  },
  {
    name: 'Public Transparency',
    desc: 'Live taxonomy, department directories, and simulated civic projects with clear source attribution and zero PII.',
    icon: FileSearch,
    to: '/transparency',
    tone: 'teal' as const,
  },
];

export const LandingPage: React.FC = () => {
  const { data: health, loading, error } = useHealth();
  const { t } = useLanguage();

  return (
    <div>
      {/* Hero Section */}
      <section className="relative bg-navy-900 text-white civic-grid-pattern overflow-hidden">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 sm:py-22 lg:py-24">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
            <div className="lg:col-span-7">
              <div className="inline-flex flex-wrap items-center gap-2 px-3 py-1 rounded-full bg-white/10 border border-white/15 text-xs font-medium text-saffron-200 mb-5">
                <span>{t('landing.heroBadgePilot')}</span>
                <span aria-hidden="true">•</span>
                <span>{t('landing.heroBadgePrototype')}</span>
              </div>

              <h1 className="text-3xl sm:text-4xl lg:text-5xl font-bold tracking-tight leading-tight">
                {t('landing.tagline')}
              </h1>

              <p className="mt-5 text-base sm:text-lg text-navy-100 leading-relaxed max-w-2xl">
                <strong className="text-white">JanaSetu (जनसेतु)</strong> connects citizens,
                simulated government departments, and public transparency dashboards through
                jurisdiction-aware routing, evidence-based verification, and accountable workflows.
              </p>

              <div className="mt-8 flex flex-wrap gap-3">
                <Link to="/transparency">
                  <Button variant="accent" size="lg">
                    {t('landing.exploreTransparency')}
                    <ArrowRight className="w-4 h-4" aria-hidden="true" />
                  </Button>
                </Link>
                <Link to="/login">
                  <Button
                    variant="outline"
                    size="lg"
                    className="bg-white/10 border-white/25 text-white hover:bg-white/20"
                  >
                    {t('landing.signInDemo')}
                  </Button>
                </Link>
              </div>
            </div>

            {/* Live Platform Status Card (real backend health call!) */}
            <div className="lg:col-span-5">
              <div className="bg-navy-800/90 border border-white/15 rounded-2xl p-6 shadow-elevated">
                <div className="flex items-center justify-between gap-2 pb-4 border-b border-white/10">
                  <div className="flex items-center gap-2">
                    <Server className="w-4 h-4 text-saffron-300" aria-hidden="true" />
                    <h2 className="text-sm font-semibold text-white">{t('landing.liveApiStatus')}</h2>
                  </div>
                  {loading ? (
                    <Badge tone="slate">Checking...</Badge>
                  ) : error ? (
                    <Badge tone="red">Offline</Badge>
                  ) : (
                    <Badge tone="teal">
                      <CheckCircle2 className="w-3 h-3" aria-hidden="true" />
                      Healthy
                    </Badge>
                  )}
                </div>

                {loading && (
                  <p className="text-sm text-navy-200 py-6">
                    Contacting FastAPI backend at <code className="text-xs">{APP_CONFIG.apiBaseUrl}/health</code>...
                  </p>
                )}

                {error && (
                  <div className="py-5 text-sm text-red-200">
                    <p className="font-medium">Backend API is currently unreachable.</p>
                    <p className="text-xs text-navy-200 mt-1">
                      Start the FastAPI server on port 8000 to verify live integration.
                    </p>
                  </div>
                )}

                {health && (
                  <dl className="mt-4 space-y-3 text-sm">
                    <div className="flex justify-between gap-4">
                      <dt className="text-navy-300">Service</dt>
                      <dd className="text-white font-medium">
                        {health.service} v{health.version}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-navy-300">Environment</dt>
                      <dd className="text-white capitalize">{health.environment}</dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-navy-300">Database Configured</dt>
                      <dd className="text-white">
                        {health.integrations.database_configured ? 'Yes' : 'Not yet linked'}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-navy-300">Supabase Auth</dt>
                      <dd className="text-white">
                        {health.integrations.supabase_auth_configured ? 'Configured' : 'Pending env keys'}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-4">
                      <dt className="text-navy-300">Dev Demo Auth</dt>
                      <dd className="text-saffron-300">
                        {health.integrations.demo_auth_enabled ? 'Enabled (local only)' : 'Disabled'}
                      </dd>
                    </div>
                  </dl>
                )}

                <p className="mt-5 pt-4 border-t border-white/10 text-[11px] text-navy-300 leading-relaxed">
                  Status fetched live from <code>GET /api/v1/health</code>. Zero fabricated metrics
                  are displayed on this landing page.
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Core Workflow Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14 sm:py-16">
        <div className="max-w-2xl">
          <Badge tone="navy">{t('landing.workflowBadge')}</Badge>
          <h2 className="text-2xl sm:text-3xl font-bold text-navy-900 mt-3 tracking-tight">
            {t('landing.workflowTitle')}
          </h2>
          <p className="text-sm sm:text-base text-navy-600 mt-2">
            Every civic issue follows a traceable lifecycle with backend-enforced permissions,
            configurable administrative routing, and honest evidence review.
          </p>
        </div>

        <div className="mt-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          {workflowSteps.map((item) => {
            const Icon = item.icon;
            return (
              <Card key={item.step}>
                <CardContent>
                  <div className="flex items-center justify-between mb-4">
                    <div className="w-10 h-10 rounded-lg bg-navy-50 text-navy-800 flex items-center justify-center">
                      <Icon className="w-5 h-5" aria-hidden="true" />
                    </div>
                    <span className="text-xs font-bold text-saffron-600 tracking-widest">
                      {item.step}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-navy-900">{item.title}</h3>
                  <p className="text-sm text-navy-600 mt-1.5 leading-relaxed">{item.desc}</p>
                </CardContent>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Platform Portals Section */}
      <section className="bg-white border-y border-navy-100 py-14 sm:py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
            <div>
              <Badge tone="saffron">{t('landing.portalsBadge')}</Badge>
              <h2 className="text-2xl sm:text-3xl font-bold text-navy-900 mt-3 tracking-tight">
                {t('landing.portalsTitle')}
              </h2>
            </div>
            <Link to="/register">
              <Button variant="outline" size="sm">
                {t('landing.createCitizenAccount')}
              </Button>
            </Link>
          </div>

          <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-6">
            {modules.map((mod) => {
              const Icon = mod.icon;
              return (
                <Card key={mod.name} className="flex flex-col">
                  <CardContent className="flex-1 flex flex-col">
                    <Badge tone={mod.tone} className="self-start mb-3">
                      <Icon className="w-3 h-3" aria-hidden="true" />
                      {mod.name}
                    </Badge>
                    <p className="text-sm text-navy-600 leading-relaxed flex-1">{mod.desc}</p>
                    <Link to={mod.to} className="mt-5">
                      <Button variant="outline" size="sm" fullWidth>
                        Open {mod.name}
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Button>
                    </Link>
                  </CardContent>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      {/* Honest Engineering Principles */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-14">
        <Card className="bg-navy-50 border-navy-200">
          <CardContent className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div>
              <h3 className="text-sm font-bold text-navy-900">Configurable Hierarchy</h3>
              <p className="text-xs text-navy-700 mt-1.5 leading-relaxed">
                Local streets, state highways, national highways, and utilities route through
                database rules across 8 government levels — ready to expand beyond Coimbatore.
              </p>
            </div>
            <div>
              <h3 className="text-sm font-bold text-navy-900">Honest Verification</h3>
              <p className="text-xs text-navy-700 mt-1.5 leading-relaxed">
                Photos alone never prove a repair. Verification combines metadata, SHA-256 hashes,
                advisory image checks, citizen feedback, and human supervisor approval.
              </p>
            </div>
            <div>
              <h3 className="text-sm font-bold text-navy-900">Privacy by Default</h3>
              <p className="text-xs text-navy-700 mt-1.5 leading-relaxed">
                Public endpoints strip emails, phones, exact addresses, and internal notes. Audit
                logs are standard timestamped PostgreSQL records (not claimed as blockchain).
              </p>
            </div>
          </CardContent>
        </Card>
      </section>
    </div>
  );
};
