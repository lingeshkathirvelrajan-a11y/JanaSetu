import React from 'react';
import { NavLink } from 'react-router-dom';
import { BarChart3, FolderKanban, ListChecks, Map } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';
import { cn } from '../utils/cn';

export const TransparencyNav: React.FC = () => {
  const { t } = useLanguage();

  const navItems = [
    { to: '/transparency', label: t('nav.overview'), icon: BarChart3, end: true },
    { to: '/transparency/map', label: t('nav.publicMap'), icon: Map, end: true },
    { to: '/transparency/issues', label: t('nav.publicIssues'), icon: ListChecks, end: false },
    { to: '/transparency/projects', label: t('nav.publicProjects'), icon: FolderKanban, end: true },
  ];

  return (
    <nav
      aria-label={t('transparency.navLabel')}
      className="flex flex-wrap gap-1.5 border-b border-navy-100 pb-3 mb-6"
    >
      {navItems.map(({ to, label, icon: Icon, end }) => (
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
