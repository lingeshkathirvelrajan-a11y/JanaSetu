import React from 'react';
import { NavLink } from 'react-router-dom';
import {
  AlertOctagon,
  BarChart3,
  ClipboardList,
  Cpu,
  LayoutDashboard,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../features/auth/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';
import { isPlatformAdminOnly } from '../types/issueStatus';
import { cn } from '../utils/cn';

const ADMIN_ROLES = new Set(['district_admin', 'state_admin', 'central_admin', 'platform_admin']);

export const GovPortalNav: React.FC = () => {
  const { user } = useAuth();
  const { t } = useLanguage();
  const isRedacted = isPlatformAdminOnly(user?.role_codes ?? []);
  const canViewAnalytics = Boolean(user?.permissions.includes('analytics:view_scoped'));
  const canViewAdmin = Boolean(user?.role_codes.some((r) => ADMIN_ROLES.has(r)));

  const items = [
    { to: '/gov', label: t('nav.overview'), icon: LayoutDashboard, end: true },
    { to: '/gov/queue', label: t('nav.issueQueue'), icon: ClipboardList, end: false },
    ...(!isRedacted
      ? [{ to: '/gov/disputes', label: t('nav.disputes'), icon: AlertOctagon, end: true }]
      : []),
    ...(canViewAnalytics
      ? [
          { to: '/gov/analytics', label: t('nav.analytics'), icon: BarChart3, end: true },
          { to: '/gov/intelligence', label: t('nav.intelligence'), icon: Cpu, end: true },
        ]
      : []),
    { to: '/gov/ai', label: t('nav.aiHub'), icon: Sparkles, end: true },
    ...(canViewAdmin
      ? [{ to: '/admin', label: t('nav.administration'), icon: ShieldCheck, end: true }]
      : []),
  ];

  return (
    <nav
      aria-label={t('gov.navLabel')}
      className="flex flex-wrap gap-1.5 border-b border-navy-100 pb-3 mb-6"
    >
      {items.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          className={({ isActive }) =>
            cn(
              'inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors',
              isActive
                ? 'bg-navy-900 text-white'
                : 'text-navy-600 hover:bg-navy-50 hover:text-navy-900'
            )
          }
        >
          <Icon className="w-3.5 h-3.5" aria-hidden="true" />
          {label}
        </NavLink>
      ))}
    </nav>
  );
};
