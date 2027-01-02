import React, { useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import type { VillageSnapshot } from '../services/dataService';
import { isVoiceInputSupported, startVoiceInput } from '../services/voiceService';
import type { AppRoute } from '../types/database';

interface HomePageProps {
  snapshot: VillageSnapshot;
  onNavigate: (route: AppRoute) => void;
  onSearchSubmit: (query: string) => void;
  onOpenVoiceReport?: () => void;
}

export const HomePage: React.FC<HomePageProps> = ({
  snapshot,
  onNavigate,
  onSearchSubmit,
  onOpenVoiceReport,
}) => {
  const { lang, t } = useLanguage();
  const [searchText, setSearchText] = useState('');
  const [listening, setListening] = useState(false);
  const [selectedUtilId, setSelectedUtilId] = useState<string | null>(null);

  const villageName = lang === 'mr' ? snapshot.village.village_name_mr : snapshot.village.village_name_en;
  const topWork = snapshot.works[0];
  const received = snapshot.finance.filter((f) => f.tx_type === 'income').reduce((a, b) => a + b.amount, 0);
  const spent = snapshot.finance.filter((f) => f.tx_type === 'expense').reduce((a, b) => a + b.amount, 0);
  const spentPct = received > 0 ? Math.min(100, Math.round((spent / received) * 100)) : 0;

  return (
    <div className="flex flex-col gap-4">
      {/* 1. Official Civic Portal Banner */}
      <section className="relative bg-[#064E3B] text-white border-b border-emerald-950/30">
        <div
          className="h-[3px] w-full"
          style={{ background: 'linear-gradient(90deg, #EA580C 0%, #FFFFFF 50%, #16A34A 100%)' }}
        />
        <div className="px-4 pt-4 pb-9">
          <div className="flex items-start justify-between gap-2 mb-1">
            <h1 className="text-[24px] leading-[32px] font-bold text-white tracking-tight">
              {t('greeting')}
            </h1>
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/12 border border-white/25 shrink-0">
              <span className="material-symbols-outlined ms-filled text-amber-300 text-[15px]" aria-hidden="true">
                location_on
              </span>
              <span className="text-[11.5px] font-semibold text-white">{villageName}</span>
            </span>
          </div>
          <p className="text-[13px] leading-[19px] text-emerald-100 max-w-[290px]">
            {t('welcomeSub')}
          </p>
        </div>
      </section>

      <div className="px-4 flex flex-col gap-3.5 -mt-6 relative z-20">
        {/* 2. Search Bar + Voice Complaint Shortcut */}
        <form
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
            onSearchSubmit(searchText);
          }}
          className="w-full flex items-center gap-2 min-h-[46px] px-3.5 rounded-xl bg-white border border-slate-200 shadow-sm focus-within:border-emerald-700"
        >
          <span className="material-symbols-outlined text-slate-400 text-[20px] shrink-0" aria-hidden="true">
            search
          </span>
          <input
            type="search"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            aria-label={t('searchPlaceholder')}
            placeholder={t('searchPlaceholder')}
            className="w-full bg-transparent border-0 p-0 text-[13.5px] text-on-surface placeholder:text-slate-400 focus:ring-0"
          />
          <button
            type="button"
            onClick={() => {
              if (onOpenVoiceReport) {
                onOpenVoiceReport();
              } else if (isVoiceInputSupported()) {
                setListening(true);
                startVoiceInput(
                  lang,
                  (txt) => {
                    setSearchText(txt);
                    onSearchSubmit(txt);
                  },
                  () => setListening(false)
                );
              }
            }}
            aria-label="Voice Search"
            className={`inline-flex items-center justify-center w-9 h-9 rounded-lg shrink-0 transition-colors ${
              listening ? 'bg-error text-white' : 'text-emerald-700 hover:bg-emerald-50'
            }`}
          >
            <span className="material-symbols-outlined text-[20px]" aria-hidden="true">
              mic
            </span>
          </button>
        </form>

        {/* 2B. One-Tap Voice Complaint Desk Button */}
        <button
          type="button"
          onClick={() => onOpenVoiceReport?.()}
          className="w-full rounded-xl bg-white border border-slate-200 border-l-4 border-l-[#065F46] text-on-surface px-3.5 py-3 shadow-xs flex items-center justify-between gap-3 hover:border-emerald-700/50 active:scale-[0.99] transition-all"
        >
          <div className="flex items-center gap-3 text-left">
            <span className="w-10 h-10 rounded-lg bg-[#065F46] text-white flex items-center justify-center shrink-0">
              <span className="material-symbols-outlined text-[21px]">mic</span>
            </span>
            <div>
              <div className="text-[14px] font-bold leading-tight text-slate-900">{t('voiceReportBtn')}</div>
              <div className="text-[11.5px] text-slate-500 mt-0.5">{t('voiceReportSub')}</div>
            </div>
          </div>
          <span className="material-symbols-outlined text-emerald-700 text-[20px]">arrow_forward</span>
        </button>

        {/* 2C. Live Village Utility Status + Quick Office Links */}
        <section aria-label={t('utilityStripTitle')} className="bg-white border border-slate-200 rounded-xl p-3 space-y-2.5 shadow-xs">
          <div className="flex items-center justify-between gap-1.5 flex-wrap">
            <span className="text-[12px] font-bold text-slate-800">{t('utilityStripTitle')}</span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => onNavigate('emergency')}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-red-50 border border-red-200 text-red-700 text-[10.5px] font-bold"
              >
                <span className="material-symbols-outlined text-[13px]">emergency</span>
                {lang === 'mr' ? 'आपत्कालीन सेवा' : 'Emergency'}
              </button>
              <button
                type="button"
                onClick={() => onNavigate('signing')}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-800 text-[10.5px] font-bold"
              >
                <span className="material-symbols-outlined text-[13px]">draw</span>
                {lang === 'mr' ? 'ई-स्वाक्षरी' : 'E-Sign'}
              </button>
              <button
                type="button"
                onClick={() => onNavigate('tax')}
                className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-100 border border-slate-200 text-slate-700 text-[10.5px] font-bold"
              >
                <span className="material-symbols-outlined text-[13px]">payments</span>
                {lang === 'mr' ? 'कर भरणा' : 'Pay Tax'}
              </button>
            </div>
          </div>
          <div className="grid grid-cols-3 gap-2">
            {(snapshot.utilities || []).slice(0, 3).map((u) => {
              const badgeColor =
                u.status === 'Normal'
                  ? 'bg-emerald-50 text-emerald-800 border border-emerald-200'
                  : u.status === 'Maintenance'
                    ? 'bg-amber-50 text-amber-800 border border-amber-200'
                    : 'bg-red-50 text-red-700 border border-red-200';
              const statusLabel =
                lang === 'mr'
                  ? u.status === 'Normal'
                    ? 'सुरू'
                    : u.status === 'Maintenance'
                      ? 'दुरुस्ती'
                      : 'बंद / बिघाड'
                  : u.status;
              const isSelected = selectedUtilId === u.id;
              return (
                <button
                  key={u.id}
                  type="button"
                  onClick={() => setSelectedUtilId(isSelected ? null : u.id)}
                  className={`text-left rounded-lg bg-slate-50 border p-2 flex flex-col gap-1 transition-colors ${
                    isSelected ? 'border-primary bg-emerald-50/60' : 'border-slate-200'
                  }`}
                >
                  <div className="text-[11px] font-bold text-slate-800 truncate">
                    {lang === 'mr' ? u.label_mr : u.label_en}
                  </div>
                  <span className={`self-start px-1.5 py-0.5 rounded text-[10px] font-bold ${badgeColor}`}>
                    {statusLabel}
                  </span>
                </button>
              );
            })}
          </div>
          {selectedUtilId && (() => {
            const active = (snapshot.utilities || []).find((u) => u.id === selectedUtilId);
            if (!active) return null;
            return (
              <div className="text-[11.5px] text-on-surface-variant bg-surface border border-outline-variant rounded-lg px-2.5 py-2">
                <b className="text-on-surface">{lang === 'mr' ? active.label_mr : active.label_en}:</b>{' '}
                {lang === 'mr' ? active.detail_mr : active.detail_en}
              </div>
            );
          })()}
        </section>

        {/* 3. 2x2 Citizen Services Grid */}
        <section aria-label="Quick Services">
          <div className="grid grid-cols-2 gap-2.5 items-stretch">
            <button
              type="button"
              onClick={() => onNavigate('complaints')}
              className="text-left h-full bg-white border border-slate-200 hover:border-emerald-700/50 rounded-xl p-3 flex flex-col justify-between gap-2.5 shadow-xs active:scale-[0.98] transition-all"
            >
              <div className="flex items-center justify-between w-full">
                <span className="w-9 h-9 rounded-lg bg-red-50 border border-red-100 flex items-center justify-center text-red-700">
                  <span className="material-symbols-outlined ms-filled text-[20px]">campaign</span>
                </span>
                <span className="material-symbols-outlined text-slate-400 text-[18px]">chevron_right</span>
              </div>
              <div>
                <h2 className="text-[14.5px] font-bold text-slate-900">{t('tile1Title')}</h2>
                <p className="text-[11.5px] text-slate-500 leading-snug mt-0.5">{t('tile1Sub')}</p>
              </div>
            </button>

            <button
              type="button"
              onClick={() => onNavigate('certificates')}
              className="text-left h-full bg-white border border-slate-200 hover:border-emerald-700/50 rounded-xl p-3 flex flex-col justify-between gap-2.5 shadow-xs active:scale-[0.98] transition-all"
            >
              <div className="flex items-center justify-between w-full">
                <span className="w-9 h-9 rounded-lg bg-blue-50 border border-blue-100 flex items-center justify-center text-blue-700">
                  <span className="material-symbols-outlined ms-filled text-[20px]">description</span>
                </span>
                <span className="material-symbols-outlined text-slate-400 text-[18px]">chevron_right</span>
              </div>
              <div>
                <h2 className="text-[14.5px] font-bold text-slate-900">{t('tile2Title')}</h2>
                <p className="text-[11.5px] text-slate-500 leading-snug mt-0.5">{t('tile2Sub')}</p>
              </div>
            </button>

            <button
              type="button"
              onClick={() => onNavigate('schemes')}
              className="text-left h-full bg-white border border-slate-200 hover:border-emerald-700/50 rounded-xl p-3 flex flex-col justify-between gap-2.5 shadow-xs active:scale-[0.98] transition-all"
            >
              <div className="flex items-center justify-between w-full">
                <span className="w-9 h-9 rounded-lg bg-emerald-50 border border-emerald-100 flex items-center justify-center text-emerald-700">
                  <span className="material-symbols-outlined ms-filled text-[20px]">eco</span>
                </span>
                <span className="material-symbols-outlined text-slate-400 text-[18px]">chevron_right</span>
              </div>
              <div>
                <h2 className="text-[14.5px] font-bold text-slate-900">{t('tile3Title')}</h2>
                <p className="text-[11.5px] text-slate-500 leading-snug mt-0.5">{t('tile3Sub')}</p>
              </div>
            </button>

            <button
              type="button"
              onClick={() => onNavigate('works')}
              className="text-left h-full bg-white border border-slate-200 hover:border-emerald-700/50 rounded-xl p-3 flex flex-col justify-between gap-2.5 shadow-xs active:scale-[0.98] transition-all"
            >
              <div className="flex items-center justify-between w-full">
                <span className="w-9 h-9 rounded-lg bg-amber-50 border border-amber-100 flex items-center justify-center text-amber-700">
                  <span className="material-symbols-outlined ms-filled text-[20px]">account_balance</span>
                </span>
                <span className="material-symbols-outlined text-slate-400 text-[18px]">chevron_right</span>
              </div>
              <div>
                <h2 className="text-[14.5px] font-bold text-slate-900">{t('tile4Title')}</h2>
                <p className="text-[11.5px] text-slate-500 leading-snug mt-0.5">{t('tile4Sub')}</p>
              </div>
            </button>
          </div>
        </section>

        {/* 4. Today's Notices */}
        <section className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <h2 className="text-[18px] font-bold text-on-surface">{t('noticesHeading')}</h2>
            <button
              type="button"
              onClick={() => onNavigate('notices')}
              className="inline-flex items-center gap-0.5 text-[12px] font-semibold text-primary hover:text-primary-dark"
            >
              <span>{t('viewAll')}</span>
              <span className="material-symbols-outlined text-[18px]">chevron_right</span>
            </button>
          </div>

          <div className="flex flex-col gap-2">
            {snapshot.notices.slice(0, 2).map((n) => (
              <button
                key={n.id}
                type="button"
                onClick={() => onNavigate('notices')}
                className="text-left bg-surface-container border border-outline rounded-lg p-3 shadow-sm flex items-start gap-3"
              >
                <div
                  className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 ${
                    n.is_urgent ? 'bg-info-container text-info' : 'bg-warning-container text-warning'
                  }`}
                >
                  <span className="material-symbols-outlined ms-filled text-[20px]">
                    {n.is_urgent ? 'water_drop' : 'groups'}
                  </span>
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-1 mb-0.5">
                    <h3 className="text-[14.5px] font-semibold text-on-surface truncate">
                      {lang === 'mr' ? n.title_mr : n.title_en}
                    </h3>
                    {n.is_urgent && (
                      <span className="px-2 py-0.5 rounded-full bg-error-container text-error text-[11px] font-semibold shrink-0">
                        {t('urgentBadge')}
                      </span>
                    )}
                  </div>
                  <p className="text-[12px] text-on-surface-variant line-clamp-2">
                    {lang === 'mr' ? n.body_mr : n.body_en}
                  </p>
                </div>
              </button>
            ))}
          </div>
        </section>

        {/* 5. Ongoing Works */}
        {topWork && (
          <section className="flex flex-col gap-2">
            <div className="flex items-center justify-between">
              <h2 className="text-[18px] font-bold text-on-surface">{t('worksHeading')}</h2>
              <button
                type="button"
                onClick={() => onNavigate('works')}
                className="inline-flex items-center gap-0.5 text-[12px] font-semibold text-primary hover:text-primary-dark"
              >
                <span>{t('viewAllWorks')}</span>
                <span className="material-symbols-outlined text-[18px]">chevron_right</span>
              </button>
            </div>

            <button
              type="button"
              onClick={() => onNavigate('works')}
              className="text-left bg-surface-container border border-outline rounded-lg p-3 shadow-sm flex items-center gap-3"
            >
              <img
                src={topWork.photo_urls[0] || '/images/road-work.svg'}
                alt={topWork.title_en}
                className="w-20 h-20 rounded-md object-cover shrink-0 border border-outline bg-surface"
              />
              <div className="flex-1 min-w-0 flex flex-col gap-1">
                <h3 className="text-[15px] font-semibold text-on-surface leading-snug">
                  {lang === 'mr' ? topWork.title_mr : topWork.title_en}
                </h3>
                <div className="flex items-center gap-2">
                  <div className="flex-1 h-2 rounded-full bg-surface overflow-hidden">
                    <div
                      className="h-full rounded-full bg-primary"
                      style={{ width: `${topWork.progress_percent}%` }}
                    />
                  </div>
                  <span className="text-[12px] font-metric font-semibold text-primary tabular-nums">
                    {topWork.progress_percent}%
                  </span>
                </div>
                <div className="text-[12px] text-on-surface-variant space-y-0.5">
                  <div className="flex items-center gap-1">
                    <span className="material-symbols-outlined text-[14px] text-muted">calendar_today</span>
                    <span>
                      {lang === 'mr' ? 'सुरू' : 'Started'}: {topWork.start_date}
                    </span>
                  </div>
                  <div className="flex items-center gap-1">
                    <span className="material-symbols-outlined text-[14px] text-muted">event_available</span>
                    <span>
                      {lang === 'mr' ? 'अंदाजित पूर्ण' : 'Est. End'}: {topWork.expected_end_date}
                    </span>
                  </div>
                </div>
              </div>
            </button>
          </section>
        )}

        {/* 6. Budget Transparency */}
        <section className="flex flex-col gap-2 pb-2">
          <h2 className="text-[18px] font-bold text-on-surface">{t('budgetHeading')}</h2>
          <button
            type="button"
            onClick={() => onNavigate('works')}
            className="text-left bg-surface-container border border-outline rounded-lg p-4 shadow-sm flex flex-col gap-3"
          >
            <div className="flex flex-col gap-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[12px] font-semibold text-on-surface-variant">{t('receivedLabel')}</span>
                <span className="text-[14px] font-metric font-bold text-primary tabular-nums">
                  ₹{(received / 100000).toFixed(2)} {lang === 'mr' ? 'लाख' : 'Lakh'}
                </span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-primary-container overflow-hidden">
                <div className="h-full w-full rounded-full bg-primary" />
              </div>
            </div>

            <div className="flex flex-col gap-1">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[12px] font-semibold text-on-surface-variant">
                  {t('spentLabel')} ({spentPct}%)
                </span>
                <span className="text-[14px] font-metric font-bold text-warning tabular-nums">
                  ₹{(spent / 100000).toFixed(2)} {lang === 'mr' ? 'लाख' : 'Lakh'}
                </span>
              </div>
              <div className="w-full h-2.5 rounded-full bg-warning-container overflow-hidden">
                <div className="h-full rounded-full bg-amber-600" style={{ width: `${spentPct}%` }} />
              </div>
            </div>
          </button>
        </section>
      </div>
    </div>
  );
};
