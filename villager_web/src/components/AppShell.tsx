import React from 'react';
import { useLanguage } from '../context/LanguageContext';
import type { AppRoute } from '../types/database';

interface AppShellProps {
  route: AppRoute;
  onNavigate: (route: AppRoute) => void;
  canGoBack?: boolean;
  onBack?: () => void;
  unreadNoticesCount: number;
  villageName: string;
  onOpenGramMitra: () => void;
  children: React.ReactNode;
}

const NAV_TABS: Array<{ id: AppRoute; icon: string; labelKey: string }> = [
  { id: 'home', icon: 'home', labelKey: 'navHome' },
  { id: 'services', icon: 'grid_view', labelKey: 'navServices' },
  { id: 'complaints', icon: 'assignment', labelKey: 'navComplaints' },
  { id: 'schemes', icon: 'eco', labelKey: 'navSchemes' },
  { id: 'profile', icon: 'person', labelKey: 'navProfile' },
];

const SECONDARY_ROUTES: AppRoute[] = [
  'works',
  'certificates',
  'notices',
  'sabha',
  'waste',
  'emergency',
  'signing',
  'tax',
  'verify',
];

export const AppShell: React.FC<AppShellProps> = ({
  route,
  onNavigate,
  canGoBack = false,
  onBack,
  unreadNoticesCount,
  villageName,
  onOpenGramMitra,
  children,
}) => {
  const { lang, toggleLang, t } = useLanguage();

  const isSecondary = SECONDARY_ROUTES.includes(route);
  const showBackBtn = canGoBack || isSecondary || route !== 'home';
  const activeTab: AppRoute = isSecondary ? 'services' : route;

  return (
    <div className="min-h-screen bg-surface flex justify-center">
      <div className="min-h-screen w-full max-w-[430px] bg-surface flex flex-col relative pb-28 shadow-sm">
        {/* Sticky 56px Top App Bar */}
        <header className="sticky top-0 z-30 h-[56px] bg-surface-container border-b border-outline px-4 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2 min-w-0">
            {showBackBtn ? (
              <button
                type="button"
                onClick={() => (onBack ? onBack() : onNavigate(isSecondary ? 'services' : 'home'))}
                aria-label={t('back')}
                className="w-9 h-9 rounded-full bg-surface text-on-surface flex items-center justify-center shrink-0 hover:bg-primary-container transition-colors"
              >
                <span className="material-symbols-outlined text-[20px]">arrow_back</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={() => onNavigate('home')}
                className="w-9 h-9 rounded-md bg-primary-container flex items-center justify-center shrink-0"
                aria-label={t('brandTitle')}
              >
                <svg className="w-6 h-6 text-primary" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                  <path d="M12 3L4 9v2h16V9l-8-6zm-5 9v7h2v-7H7zm4 0v7h2v-7h-2zm4 0v7h2v-7h-2zM3 20v2h18v-2H3z" />
                </svg>
              </button>
            )}
            <button
              type="button"
              onClick={() => onNavigate('home')}
              className="min-w-0 text-left"
            >
              <div className="text-[15px] font-semibold text-on-surface leading-tight truncate">
                {t('brandTitle')}
              </div>
              <div className="text-[12px] text-on-surface-variant leading-tight truncate">
                {villageName}
              </div>
            </button>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={toggleLang}
              aria-label="भाषा बदला / Switch Language"
              className="inline-flex items-center gap-1 min-h-8 px-2.5 rounded-full bg-primary-container border border-outline text-on-primary-container hover:bg-primary-tint transition-colors"
            >
              <span className={`text-[12px] ${lang === 'mr' ? 'font-bold text-primary' : 'text-muted'}`}>
                मराठी
              </span>
              <span className="text-[11px] text-muted">|</span>
              <span className={`text-[12px] font-metric ${lang === 'en' ? 'font-bold text-primary' : 'text-muted'}`}>
                EN
              </span>
            </button>

            <button
              type="button"
              onClick={() => onNavigate('notices')}
              aria-label={t('noticesHeading')}
              className="relative inline-flex items-center justify-center w-10 h-10 rounded-full bg-surface text-on-surface hover:bg-primary-container transition-colors"
            >
              <span className="material-symbols-outlined text-[21px]" aria-hidden="true">
                notifications
              </span>
              {unreadNoticesCount > 0 && (
                <span className="absolute top-1 right-1 inline-flex items-center justify-center min-w-4 h-4 px-1 rounded-full bg-error text-on-primary text-[11px] font-metric font-semibold leading-none">
                  {unreadNoticesCount}
                </span>
              )}
            </button>

            <button
              type="button"
              onClick={() => onNavigate('profile')}
              aria-label={t('navProfile')}
              className="inline-flex items-center justify-center w-9 h-9 rounded-full bg-primary text-on-primary shrink-0"
            >
              <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
                person
              </span>
            </button>
          </div>
        </header>

        <main className="flex-1 flex flex-col">{children}</main>

        {/* Floating Action Button: Gram Mitra AI */}
        <div className="fixed bottom-20 z-30 w-full max-w-[430px] pointer-events-none flex justify-end px-4">
          <button
            type="button"
            onClick={onOpenGramMitra}
            className="pointer-events-auto inline-flex items-center justify-center gap-1.5 min-h-[44px] px-4 py-2 rounded-full bg-emerald-800 text-white border border-emerald-700 hover:bg-emerald-900 shadow-md active:scale-95 transition-all"
          >
            <span className="material-symbols-outlined ms-filled text-[18px]" aria-hidden="true">
              support_agent
            </span>
            <span className="text-[13.5px] font-semibold tracking-tight">{t('gramMitra')}</span>
          </button>
        </div>

        {/* Fixed 5-Tab Bottom Navigation Bar (68px) */}
        <nav
          aria-label="Primary Navigation"
          className="fixed bottom-0 z-30 w-full max-w-[430px] h-[68px] bg-surface-container border-t border-outline grid grid-cols-5 items-center px-1"
        >
          {NAV_TABS.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => onNavigate(tab.id)}
                aria-current={isActive ? 'page' : undefined}
                className={`flex flex-col items-center justify-center gap-0.5 py-1 transition-colors ${
                  isActive ? 'text-primary font-semibold' : 'text-on-surface-variant hover:text-primary'
                }`}
              >
                <span
                  className={`material-symbols-outlined text-[24px] ${isActive ? 'ms-filled' : ''}`}
                  aria-hidden="true"
                >
                  {tab.icon}
                </span>
                <span className="text-[11px] font-semibold">{t(tab.labelKey)}</span>
              </button>
            );
          })}
        </nav>
      </div>
    </div>
  );
};
