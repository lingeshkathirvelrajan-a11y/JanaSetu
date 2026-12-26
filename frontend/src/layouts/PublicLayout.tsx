import React, { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import { Menu, X, LogOut, UserCircle } from 'lucide-react';
import { Logo } from '../components/Logo';
import { DemoBanner } from '../components/DemoBanner';
import { NotificationBell } from '../components/NotificationBell';
import { LanguageSwitcher } from '../components/LanguageSwitcher';
import { CivicAssistantWidget } from '../components/CivicAssistantWidget';
import { Button } from '../components/Button';
import { useAuth } from '../features/auth/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';
import { cn } from '../utils/cn';
import { APP_CONFIG } from '../utils/constants';

export const PublicLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { isAuthenticated, user, signOut } = useAuth();
  const { t, languageError, clearLanguageError } = useLanguage();
  const navigate = useNavigate();

  const navItems = [
    { to: '/', label: t('nav.home'), end: true },
    { to: '/transparency', label: t('nav.transparency') },
    { to: '/citizen', label: t('nav.citizenPortal') },
    { to: '/gov', label: t('nav.govOps') },
    { to: '/admin', label: t('nav.admin') },
  ];

  const handleSignOut = async () => {
    await signOut();
    setMobileOpen(false);
    navigate('/');
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#f6f7f9]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-navy-900 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white focus:shadow-lg"
      >
        {t('nav.skipToContent')}
      </a>
      <DemoBanner />
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur border-b border-navy-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-2 xl:gap-4">
          <Link to="/" className="shrink-0" aria-label="JanaSetu Home">
            <Logo />
          </Link>

          <nav aria-label={t('nav.primaryNavigation')} className="hidden lg:flex items-center gap-0.5 xl:gap-1 min-w-0">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    'px-2 xl:px-3 py-1.5 xl:py-2 rounded-lg text-xs xl:text-sm font-medium whitespace-nowrap transition-colors',
                    isActive
                      ? 'bg-navy-50 text-navy-900'
                      : 'text-navy-600 hover:text-navy-900 hover:bg-navy-50/60'
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden lg:flex items-center gap-1.5 xl:gap-2.5 shrink-0">
            <LanguageSwitcher />
            {isAuthenticated && user ? (
              <>
                <NotificationBell />
                <span className="hidden xl:inline-flex items-center gap-1.5 text-xs font-medium text-navy-700 bg-navy-50 px-2.5 py-1.5 rounded-full border border-navy-100">
                  <UserCircle className="w-3.5 h-3.5 text-civicteal-500" aria-hidden="true" />
                  <span className="max-w-[110px] truncate">{user.full_name}</span>
                </span>
                <Button variant="outline" size="sm" onClick={handleSignOut} className="whitespace-nowrap">
                  <LogOut className="w-3.5 h-3.5" aria-hidden="true" />
                  {t('common.signOut')}
                </Button>
              </>
            ) : (
              <>
                <Link to="/login">
                  <Button variant="outline" size="sm">
                    {t('common.signIn')}
                  </Button>
                </Link>
                <Link to="/register">
                  <Button variant="primary" size="sm">
                    {t('common.register')}
                  </Button>
                </Link>
              </>
            )}
          </div>

          <div className="flex lg:hidden items-center gap-1.5 shrink-0">
            {isAuthenticated && user && <NotificationBell compact />}
            <button
              type="button"
              className="inline-flex items-center justify-center p-2 rounded-lg text-navy-700 hover:bg-navy-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-navy-500"
              aria-label={mobileOpen ? t('nav.closeMenu') : t('nav.openMenu')}
              aria-expanded={mobileOpen}
              onClick={() => setMobileOpen((prev) => !prev)}
            >
              {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {languageError && (
          <div
            role="alert"
            className="bg-red-50 border-t border-red-200 px-4 py-2 text-xs text-red-900 flex items-center justify-between gap-3"
          >
            <span>{languageError}</span>
            <button
              type="button"
              onClick={clearLanguageError}
              className="font-semibold underline hover:text-red-700 shrink-0"
            >
              {t('common.close')}
            </button>
          </div>
        )}

        {mobileOpen && (
          <div className="lg:hidden border-t border-navy-100 bg-white px-4 py-3 space-y-2">
            <div className="flex items-center justify-between px-1 pb-2 border-b border-navy-100">
              <span className="text-xs font-medium text-navy-600">{t('nav.languageSwitcherLabel')}</span>
              <LanguageSwitcher compact />
            </div>
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  cn(
                    'block px-3 py-2 rounded-lg text-sm font-medium',
                    isActive ? 'bg-navy-50 text-navy-900' : 'text-navy-600 hover:bg-navy-50'
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
            <div className="pt-3 mt-2 border-t border-navy-100 flex flex-col gap-2">
              {isAuthenticated && user ? (
                <>
                  <p className="text-xs text-navy-600 px-3">
                    {t('nav.signedInAs')} {user.full_name}
                  </p>
                  <Button variant="outline" fullWidth onClick={handleSignOut}>
                    {t('common.signOut')}
                  </Button>
                </>
              ) : (
                <>
                  <Link to="/login" onClick={() => setMobileOpen(false)}>
                    <Button variant="outline" fullWidth>
                      {t('common.signIn')}
                    </Button>
                  </Link>
                  <Link to="/register" onClick={() => setMobileOpen(false)}>
                    <Button variant="primary" fullWidth>
                      {t('common.register')}
                    </Button>
                  </Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      <main id="main-content" className="flex-1" tabIndex={-1}>{children}</main>

      <footer className="bg-navy-900 text-navy-100 border-t border-navy-800 mt-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 grid grid-cols-1 md:grid-cols-3 gap-8">
          <div>
            <Logo variant="light" />
            <p className="text-sm text-navy-200 mt-3 max-w-sm leading-relaxed">
              {APP_CONFIG.tagline} A unified civic-technology prototype designed around
              Coimbatore, Tamil Nadu with a nationwide-ready administrative architecture.
            </p>
          </div>

          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-saffron-300 mb-3">
              Portals
            </h2>
            <ul className="space-y-2 text-sm text-navy-200">
              <li>
                <Link to="/transparency" className="hover:text-white transition-colors">
                  Public Transparency
                </Link>
              </li>
              <li>
                <Link to="/citizen" className="hover:text-white transition-colors">
                  Citizen Portal
                </Link>
              </li>
              <li>
                <Link to="/gov" className="hover:text-white transition-colors">
                  Government Operations (Simulated)
                </Link>
              </li>
              <li>
                <Link to="/admin" className="hover:text-white transition-colors">
                  Admin Console (Simulated)
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h2 className="text-xs font-semibold uppercase tracking-wider text-saffron-300 mb-3">
              Important Notice
            </h2>
            <p className="text-xs text-navy-200 leading-relaxed">
              JanaSetu is an independent academic prototype. It is <strong>not</strong> endorsed by,
              affiliated with, or connected to any real government authority. All departments,
              accounts, metrics, and projects shown are simulated demonstration records.
            </p>
          </div>
        </div>
        <div className="border-t border-navy-800">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-navy-300">
            <span>© 2026 JanaSetu (जनसेतु) — Academic Prototype</span>
            <span>Pilot Region: {APP_CONFIG.pilotRegion}</span>
          </div>
        </div>
      </footer>
      <CivicAssistantWidget />
    </div>
  );
};
