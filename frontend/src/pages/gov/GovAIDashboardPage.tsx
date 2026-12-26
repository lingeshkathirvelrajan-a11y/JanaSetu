import React from 'react';
import { Link } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Bot,
  Camera,
  CheckCircle2,
  FileText,
  Info,
  Lock,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { DashboardLayout } from '../../layouts/DashboardLayout';
import { GovPortalNav } from '../../components/GovPortalNav';
import { CivicPredictionSection } from '../../components/CivicPredictionSection';
import { openCivicAssistant } from '../../components/CivicAssistantWidget';
import { Card, CardContent, CardHeader } from '../../components/Card';
import { Badge } from '../../components/Badge';
import { Button } from '../../components/Button';
import { ErrorBanner, LoadingState } from '../../components/FeedbackStates';
import { useAuth } from '../../features/auth/AuthContext';
import { useLanguage } from '../../contexts/LanguageContext';
import { useHealth } from '../../hooks/useHealth';
import { isPlatformAdminOnly } from '../../types/issueStatus';

export const GovAIDashboardPage: React.FC = () => {
  const { user } = useAuth();
  const { t } = useLanguage();
  const { data: health, loading: healthLoading, error: healthError } = useHealth();

  const canViewAnalytics = Boolean(user?.permissions.includes('analytics:view_scoped'));
  const isRedacted = isPlatformAdminOnly(user?.role_codes ?? []);

  return (
    <DashboardLayout
      title={t('aiHub.pageTitle')}
      subtitle={t('aiHub.pageSubtitle')}
      portalLabel={t('aiHub.portalLabel')}
      portalTone="saffron"
    >
      <GovPortalNav />

      <div className="space-y-6 overflow-x-hidden">
        {/* Honest API Reachability Status Card (never infers Gemini availability) */}
        <Card>
          <CardHeader className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-navy-900 flex items-center gap-2">
              <Activity className="w-4 h-4 text-civicteal-600 shrink-0" aria-hidden="true" />
              {t('aiHub.healthTitle')}
            </h2>
            {!healthLoading && !healthError && health?.status === 'ok' && (
              <div className="flex flex-wrap items-center gap-2">
                <Badge tone="teal">
                  <CheckCircle2 className="w-3.5 h-3.5" aria-hidden="true" />
                  {t('aiHub.healthReachable')}
                </Badge>
                <Badge tone="slate">
                  {t('aiHub.healthVersionLabel', { version: health.version })}
                </Badge>
              </div>
            )}
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {healthLoading && <LoadingState label={t('aiHub.healthLoading')} />}
            {!healthLoading && healthError && (
              <ErrorBanner
                title={t('aiHub.healthUnavailableTitle')}
                message={t('aiHub.healthUnavailableBody')}
              />
            )}
            <p className="text-navy-600 leading-relaxed [overflow-wrap:anywhere]">
              {t('aiHub.healthScopeNote')}
            </p>
          </CardContent>
        </Card>

        {/* Advisory / Read-Only Governance Notice */}
        <div className="rounded-xl border border-navy-200 bg-navy-50/70 px-4 py-3 text-xs text-navy-800 space-y-2">
          <div className="flex items-start gap-2.5">
            <Info className="w-4 h-4 text-navy-700 mt-0.5 shrink-0" aria-hidden="true" />
            <div className="space-y-1 min-w-0">
              <p className="font-semibold text-navy-900">{t('aiHub.governanceTitle')}</p>
              <p className="[overflow-wrap:anywhere]">{t('aiHub.governanceBody')}</p>
            </div>
          </div>
          {isRedacted && (
            <div className="flex items-start gap-2.5 pt-2 border-t border-navy-200/70">
              <ShieldCheck className="w-4 h-4 text-blue-700 mt-0.5 shrink-0" aria-hidden="true" />
              <div className="flex flex-wrap items-center gap-2 min-w-0">
                <Badge tone="blue">{t('aiHub.platformRedactedBadge')}</Badge>
                <span className="text-navy-700 [overflow-wrap:anywhere]">
                  {t('aiHub.platformRedactedNotice')}
                </span>
              </div>
            </div>
          )}
        </div>

        {/* 2x2 AI Capabilities Overview */}
        <section aria-labelledby="ai-capabilities-heading" className="space-y-3">
          <div className="space-y-0.5">
            <h2
              id="ai-capabilities-heading"
              className="text-base font-bold text-navy-900 flex items-center gap-2"
            >
              <Sparkles className="w-4 h-4 text-saffron-600 shrink-0" aria-hidden="true" />
              {t('aiHub.capabilitiesHeading')}
            </h2>
            <p className="text-xs text-navy-600 [overflow-wrap:anywhere]">
              {t('aiHub.capabilitiesSubtitle')}
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Module 15 — Smart Civic Assistant */}
            <Card className="flex flex-col min-w-0">
              <CardHeader className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge tone="navy">{t('aiHub.m15Badge')}</Badge>
                  <Badge tone="teal">{t('aiHub.statusAvailable')}</Badge>
                </div>
                <h3 className="text-sm font-bold text-navy-900 flex items-center gap-2 [overflow-wrap:anywhere]">
                  <Bot className="w-4 h-4 text-civicteal-600 shrink-0" aria-hidden="true" />
                  {t('aiHub.m15Title')}
                </h3>
              </CardHeader>
              <CardContent className="flex-1 flex flex-col justify-between gap-4 text-xs">
                <div className="space-y-2.5">
                  <p className="text-navy-700 leading-relaxed [overflow-wrap:anywhere]">
                    {t('aiHub.m15Description')}
                  </p>
                  <p className="rounded-lg border border-navy-100 bg-navy-50/50 p-2.5 text-[11px] text-navy-600 [overflow-wrap:anywhere]">
                    <strong className="text-navy-800">{t('aiHub.privacyLabel')}:</strong>{' '}
                    {t('aiHub.m15Privacy')}
                  </p>
                </div>
                <div>
                  <Button variant="primary" size="sm" onClick={() => openCivicAssistant()}>
                    <Bot className="w-3.5 h-3.5" aria-hidden="true" />
                    {t('aiHub.m15Action')}
                  </Button>
                </div>
              </CardContent>
            </Card>

            {/* Module 16 — Complaint Analysis (Citizen Intake Only) */}
            <Card className="flex flex-col min-w-0 border-slate-200 bg-slate-50/40">
              <CardHeader className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge tone="navy">{t('aiHub.m16Badge')}</Badge>
                  <Badge tone="slate">{t('aiHub.statusCitizenOnly')}</Badge>
                </div>
                <h3 className="text-sm font-bold text-navy-900 flex items-center gap-2 [overflow-wrap:anywhere]">
                  <FileText className="w-4 h-4 text-navy-600 shrink-0" aria-hidden="true" />
                  {t('aiHub.m16Title')}
                </h3>
              </CardHeader>
              <CardContent className="flex-1 flex flex-col justify-between gap-4 text-xs">
                <div className="space-y-2.5">
                  <p className="text-navy-700 leading-relaxed [overflow-wrap:anywhere]">
                    {t('aiHub.m16Description')}
                  </p>
                  <p className="rounded-lg border border-navy-100 bg-white p-2.5 text-[11px] text-navy-600 [overflow-wrap:anywhere]">
                    <strong className="text-navy-800">{t('aiHub.privacyLabel')}:</strong>{' '}
                    {t('aiHub.m16Privacy')}
                  </p>
                </div>
                <p className="text-[11px] font-medium text-navy-600 flex items-start gap-1.5 [overflow-wrap:anywhere]">
                  <Lock className="w-3.5 h-3.5 text-slate-500 mt-0.5 shrink-0" aria-hidden="true" />
                  <span>{t('aiHub.m16RoleNote')}</span>
                </p>
              </CardContent>
            </Card>

            {/* Module 17 — Visual Civic Issue Detection (Citizen Intake Only) */}
            <Card className="flex flex-col min-w-0 border-slate-200 bg-slate-50/40">
              <CardHeader className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge tone="navy">{t('aiHub.m17Badge')}</Badge>
                  <Badge tone="slate">{t('aiHub.statusCitizenOnly')}</Badge>
                </div>
                <h3 className="text-sm font-bold text-navy-900 flex items-center gap-2 [overflow-wrap:anywhere]">
                  <Camera className="w-4 h-4 text-navy-600 shrink-0" aria-hidden="true" />
                  {t('aiHub.m17Title')}
                </h3>
              </CardHeader>
              <CardContent className="flex-1 flex flex-col justify-between gap-4 text-xs">
                <div className="space-y-2.5">
                  <p className="text-navy-700 leading-relaxed [overflow-wrap:anywhere]">
                    {t('aiHub.m17Description')}
                  </p>
                  <p className="rounded-lg border border-navy-100 bg-white p-2.5 text-[11px] text-navy-600 [overflow-wrap:anywhere]">
                    <strong className="text-navy-800">{t('aiHub.privacyLabel')}:</strong>{' '}
                    {t('aiHub.m17Privacy')}
                  </p>
                </div>
                <p className="text-[11px] font-medium text-navy-600 flex items-start gap-1.5 [overflow-wrap:anywhere]">
                  <Lock className="w-3.5 h-3.5 text-slate-500 mt-0.5 shrink-0" aria-hidden="true" />
                  <span>{t('aiHub.m17RoleNote')}</span>
                </p>
              </CardContent>
            </Card>

            {/* Module 18 — Prediction & Hotspot Intelligence */}
            <Card className="flex flex-col min-w-0">
              <CardHeader className="space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge tone="navy">{t('aiHub.m18Badge')}</Badge>
                  {canViewAnalytics ? (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge tone="teal">{t('aiHub.statusAvailable')}</Badge>
                      {isRedacted && (
                        <Badge tone="blue">{t('aiHub.statusRedacted')}</Badge>
                      )}
                    </div>
                  ) : (
                    <Badge tone="saffron">{t('aiHub.statusPermissionRequired')}</Badge>
                  )}
                </div>
                <h3 className="text-sm font-bold text-navy-900 flex items-center gap-2 [overflow-wrap:anywhere]">
                  <TrendingUp className="w-4 h-4 text-civicteal-600 shrink-0" aria-hidden="true" />
                  {t('aiHub.m18Title')}
                </h3>
              </CardHeader>
              <CardContent className="flex-1 flex flex-col justify-between gap-4 text-xs">
                <div className="space-y-2.5">
                  <p className="text-navy-700 leading-relaxed [overflow-wrap:anywhere]">
                    {t('aiHub.m18Description')}
                  </p>
                  <p className="rounded-lg border border-navy-100 bg-navy-50/50 p-2.5 text-[11px] text-navy-600 [overflow-wrap:anywhere]">
                    <strong className="text-navy-800">{t('aiHub.privacyLabel')}:</strong>{' '}
                    {t('aiHub.m18Privacy')}
                  </p>
                </div>
                {canViewAnalytics ? (
                  <div className="flex flex-wrap gap-2">
                    <a href="#ai-hub-predictions">
                      <Button variant="primary" size="sm">
                        <TrendingUp className="w-3.5 h-3.5" aria-hidden="true" />
                        {t('aiHub.m18JumpPredictions')}
                      </Button>
                    </a>
                    <Link to="/gov/intelligence">
                      <Button variant="outline" size="sm">
                        {t('aiHub.m18OpenIntelligence')}
                        <ArrowRight className="w-3.5 h-3.5" aria-hidden="true" />
                      </Button>
                    </Link>
                  </div>
                ) : (
                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-saffron-900">
                    <Lock className="w-3.5 h-3.5 text-saffron-700 shrink-0" aria-hidden="true" />
                    <span className="font-medium [overflow-wrap:anywhere]">
                      {t('aiHub.m18PermissionTag')}
                    </span>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </section>

        {/* Dedicated Module 18 Section — mounted STRICTLY when authorized */}
        {canViewAnalytics ? (
          <div id="ai-hub-predictions" className="min-w-0">
            <CivicPredictionSection />
          </div>
        ) : (
          <section aria-labelledby="m18-locked-heading">
            <Card className="border-saffron-200 bg-saffron-50/50">
              <CardContent className="flex items-start gap-3 text-xs text-saffron-900">
                <Lock className="w-5 h-5 text-saffron-700 mt-0.5 shrink-0" aria-hidden="true" />
                <div className="space-y-1 min-w-0">
                  <h2 id="m18-locked-heading" className="text-sm font-bold text-saffron-950">
                    {t('aiHub.m18LockedTitle')}
                  </h2>
                  <p className="[overflow-wrap:anywhere]">{t('aiHub.m18LockedBody')}</p>
                  <Badge tone="saffron" className="mt-1">
                    {t('aiHub.m18PermissionTag')}
                  </Badge>
                </div>
              </CardContent>
            </Card>
          </section>
        )}
      </div>
    </DashboardLayout>
  );
};
