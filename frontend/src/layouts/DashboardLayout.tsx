import React from 'react';
import { Badge } from '../components/Badge';
import { useAuth } from '../features/auth/AuthContext';
import { ROLE_LABELS } from '../utils/constants';

interface DashboardLayoutProps {
  title: string;
  subtitle: string;
  portalLabel: string;
  portalTone?: 'navy' | 'teal' | 'saffron';
  children: React.ReactNode;
}

export const DashboardLayout: React.FC<DashboardLayoutProps> = ({
  title,
  subtitle,
  portalLabel,
  portalTone = 'navy',
  children,
}) => {
  const { user } = useAuth();

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 pb-6 border-b border-navy-100">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-2">
            <Badge tone={portalTone}>{portalLabel}</Badge>
            {user?.is_demo_account && <Badge tone="saffron">Simulated Demo Account</Badge>}
            {user?.auth_source === 'demo_local' && <Badge tone="slate">Local Dev JWT</Badge>}
          </div>
          <h1 className="text-2xl sm:text-3xl font-bold text-navy-900 tracking-tight">{title}</h1>
          <p className="text-sm text-navy-600 mt-1 max-w-2xl">{subtitle}</p>
        </div>

        {user && (
          <div className="text-left md:text-right bg-white border border-navy-100 rounded-lg px-4 py-2.5 shadow-card shrink-0">
            <p className="text-xs font-medium text-navy-500">Signed in as</p>
            <p className="text-sm font-semibold text-navy-900">{user.full_name}</p>
            <p className="text-xs text-civicteal-700 mt-0.5">
              {user.role_codes.map((code) => ROLE_LABELS[code] || code).join(' • ')}
            </p>
          </div>
        )}
      </div>

      <div className="mt-6">{children}</div>
    </div>
  );
};
