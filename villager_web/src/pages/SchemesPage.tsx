import React, { useMemo, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { matchEligibleSchemes } from '../services/aiService';
import type { Scheme } from '../types/database';

interface SchemesPageProps {
  schemes: Scheme[];
}

export const SchemesPage: React.FC<SchemesPageProps> = ({ schemes }) => {
  const { lang, t } = useLanguage();
  const [category, setCategory] = useState('All');
  const [search, setSearch] = useState('');
  const [selectedScheme, setSelectedScheme] = useState<Scheme | null>(null);
  const [matcherOpen, setMatcherOpen] = useState(false);
  const [occupation, setOccupation] = useState('farmer');
  const [householdCat, setHouseholdCat] = useState('bpl');
  const [need, setNeed] = useState('solar');
  const [matchedIds, setMatchedIds] = useState<string[] | null>(null);

  const categories = [
    { id: 'All', mr: 'सर्व', en: 'All' },
    { id: 'Farmer', mr: 'शेतकरी', en: 'Farmer' },
    { id: 'Housing', mr: 'घरकुल', en: 'Housing' },
    { id: 'Energy', mr: 'ऊर्जा', en: 'Energy' },
    { id: 'Water', mr: 'पाणी', en: 'Water' },
    { id: 'Student', mr: 'विद्यार्थी', en: 'Student' },
    { id: 'Women', mr: 'महिला', en: 'Women' },
  ];

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return schemes.filter((s) => {
      if (matchedIds && !matchedIds.includes(s.id)) return false;
      if (category !== 'All' && s.category !== category) return false;
      if (!q) return true;
      return (
        s.name_en.toLowerCase().includes(q) ||
        s.name_mr.toLowerCase().includes(q) ||
        s.category.toLowerCase().includes(q)
      );
    });
  }, [schemes, category, search, matchedIds]);

  return (
    <div className="p-4 flex flex-col gap-3">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">{t('schemesTitle')}</h1>
        <p className="text-[12px] text-on-surface-variant">{t('schemesSub')}</p>
      </div>

      {/* Hero AI Eligibility Banner */}
      <div className="bg-primary-container border border-outline rounded-lg p-3.5 space-y-2">
        <div className="text-[16px] font-bold text-primary-dark">{t('schemesBannerTitle')}</div>
        <p className="text-[12.5px] text-on-surface-variant">{t('schemesBannerSub')}</p>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setMatcherOpen(true)}
            className="px-3.5 py-1.5 rounded-full bg-primary text-on-primary text-[12.5px] font-semibold shadow-sm"
          >
            {t('checkEligibility')}
          </button>
          {matchedIds && (
            <button
              type="button"
              onClick={() => setMatchedIds(null)}
              className="px-3 py-1.5 rounded-full bg-surface-container border border-outline text-[12px] font-semibold text-on-surface-variant"
            >
              {t('all')}
            </button>
          )}
        </div>
      </div>

      {/* Search */}
      <div className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-surface-container border border-outline">
        <span className="material-symbols-outlined text-muted text-[18px]">search</span>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('schemeSearch')}
          className="w-full bg-transparent border-0 p-0 text-[13.5px] focus:ring-0"
        />
      </div>

      {/* Category Chips */}
      <div className="flex gap-2 overflow-x-auto no-scrollbar">
        {categories.map((c) => {
          const active = category === c.id;
          return (
            <button
              key={c.id}
              type="button"
              onClick={() => setCategory(c.id)}
              className={`px-3.5 py-1.5 rounded-full text-[12px] font-semibold whitespace-nowrap border ${
                active
                  ? 'bg-primary text-on-primary border-primary'
                  : 'bg-surface-container text-on-surface-variant border-outline'
              }`}
            >
              {lang === 'mr' ? c.mr : c.en}
            </button>
          );
        })}
      </div>

      {/* Scheme Cards */}
      <div className="flex flex-col gap-3">
        {filtered.map((s) => (
          <div key={s.id} className="bg-surface-container border border-outline rounded-lg p-3.5 shadow-sm space-y-3">
            <div className="flex items-start gap-3">
              <img
                src={s.image_url || '/images/scheme-farmer.svg'}
                alt={s.name_en}
                className="w-16 h-16 rounded-md object-cover shrink-0 border border-outline"
              />
              <div className="flex-1 min-w-0">
                <span className="inline-block px-2 py-0.5 rounded-full bg-primary-container text-primary text-[10.5px] font-semibold mb-1">
                  {s.category}
                </span>
                <h3 className="text-[15px] font-bold text-on-surface">
                  {lang === 'mr' ? s.name_mr : s.name_en}
                </h3>
                <p className="text-[12px] text-on-surface-variant line-clamp-2">
                  {lang === 'mr' ? s.description_mr : s.description_en}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-3 gap-2 pt-2 border-t border-outline text-[11.5px]">
              <div>
                <div className="text-muted font-semibold">{t('eligibility')}</div>
                <div className="text-on-surface font-medium line-clamp-2">
                  {lang === 'mr' ? s.eligibility_mr : s.eligibility_en}
                </div>
              </div>
              <div>
                <div className="text-muted font-semibold">{t('benefit')}</div>
                <div className="text-primary font-bold">{s.benefit_amount_text}</div>
              </div>
              <div>
                <div className="text-muted font-semibold">{t('docsRequired')}</div>
                <div className="text-on-surface line-clamp-2">
                  {(lang === 'mr' ? s.required_documents_mr : s.required_documents_en).join(', ')}
                </div>
              </div>
            </div>

            <div className={s.application_url ? 'grid grid-cols-2 gap-2' : 'block'}>
              <button
                type="button"
                onClick={() => setSelectedScheme(s)}
                className="w-full py-2 rounded-md bg-primary-container text-primary font-semibold text-[12.5px]"
              >
                {t('fullInfo')}
              </button>
              {s.application_url && (
                <a
                  href={s.application_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-center py-2 rounded-md bg-primary text-on-primary font-semibold text-[12.5px]"
                >
                  {t('applyNow')} →
                </a>
              )}
            </div>
          </div>
        ))}

        {filtered.length === 0 && (
          <div className="bg-surface-container border border-outline rounded-lg p-6 text-center text-[13px] text-muted space-y-2">
            <div>{lang === 'mr' ? 'कोणतीही योजना आढळली नाही.' : 'No schemes match your filter.'}</div>
            <button
              type="button"
              onClick={() => {
                setCategory('All');
                setSearch('');
                setMatchedIds(null);
              }}
              className="px-3 py-1 rounded-full bg-primary-container text-primary text-[12px] font-semibold"
            >
              {lang === 'mr' ? 'फिल्टर साफ करा' : 'Clear Filters'}
            </button>
          </div>
        )}
      </div>

      {/* Scheme Detail Modal */}
      {selectedScheme && (
        <div
          className="fixed inset-0 z-50 flex justify-center items-end bg-black/40"
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedScheme(null);
          }}
        >
          <div className="w-full max-w-[430px] bg-surface-container rounded-t-xl p-4 space-y-3 max-h-[85vh] overflow-y-auto">
            <div className="flex items-start justify-between gap-2">
              <div>
                <span className="text-[11px] font-semibold text-primary">{selectedScheme.department}</span>
                <h3 className="text-[17px] font-bold text-on-surface">
                  {lang === 'mr' ? selectedScheme.name_mr : selectedScheme.name_en}
                </h3>
              </div>
              <button
                type="button"
                aria-label={t('close')}
                onClick={() => setSelectedScheme(null)}
                className="w-8 h-8 rounded-full bg-surface flex items-center justify-center"
              >
                <span className="material-symbols-outlined text-[18px]">close</span>
              </button>
            </div>

            <p className="text-[13px] text-on-surface-variant">
              {lang === 'mr' ? selectedScheme.description_mr : selectedScheme.description_en}
            </p>

            <div className="bg-primary-container rounded-lg p-3 text-[13px]">
              <div className="font-bold text-primary-dark">{t('benefit')}: {selectedScheme.benefit_amount_text}</div>
              <div className="text-on-surface-variant mt-1">
                <b>{t('eligibility')}:</b> {lang === 'mr' ? selectedScheme.eligibility_mr : selectedScheme.eligibility_en}
              </div>
            </div>

            <div>
              <h4 className="text-[13px] font-bold text-on-surface mb-1.5">{t('docsRequired')}</h4>
              <ul className="space-y-1 text-[13px] text-on-surface-variant">
                {(lang === 'mr' ? selectedScheme.required_documents_mr : selectedScheme.required_documents_en).map((d) => (
                  <li key={d} className="flex items-center gap-2">
                    <span className="text-primary">✓</span>
                    <span>{d}</span>
                  </li>
                ))}
              </ul>
            </div>

            {selectedScheme.application_url && (
              <a
                href={selectedScheme.application_url}
                target="_blank"
                rel="noreferrer"
                className="block w-full text-center py-2.5 rounded-md bg-primary text-on-primary font-semibold text-[14px]"
              >
                {lang === 'mr' ? 'अधिकृत पोर्टल उघडा →' : 'Open Official Portal →'}
              </a>
            )}
          </div>
        </div>
      )}

      {/* Eligibility Matcher Modal */}
      {matcherOpen && (
        <div
          className="fixed inset-0 z-50 flex justify-center items-end bg-black/40"
          onClick={(e) => {
            if (e.target === e.currentTarget) setMatcherOpen(false);
          }}
        >
          <div className="w-full max-w-[430px] bg-surface-container rounded-t-xl p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-[16px] font-bold text-on-surface">{t('checkEligibility')}</h3>
              <button
                type="button"
                onClick={() => setMatcherOpen(false)}
                className="w-8 h-8 rounded-full bg-surface flex items-center justify-center"
              >
                <span className="material-symbols-outlined text-[18px]">close</span>
              </button>
            </div>

            <div className="space-y-2.5 text-[13px]">
              <div>
                <label className="block font-semibold mb-1">{lang === 'mr' ? '१. व्यवसाय:' : '1. Occupation:'}</label>
                <select value={occupation} onChange={(e) => setOccupation(e.target.value)} className="w-full rounded-md border-outline">
                  <option value="farmer">{lang === 'mr' ? 'शेतकरी' : 'Farmer'}</option>
                  <option value="student">{lang === 'mr' ? 'विद्यार्थी' : 'Student'}</option>
                  <option value="labor">{lang === 'mr' ? 'मजूर / इतर' : 'Daily Wage / Other'}</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold mb-1">{lang === 'mr' ? '२. कुटुंब प्रवर्ग:' : '2. Household Category:'}</label>
                <select value={householdCat} onChange={(e) => setHouseholdCat(e.target.value)} className="w-full rounded-md border-outline">
                  <option value="bpl">{lang === 'mr' ? 'BPL / पिवळे रेशन कार्ड' : 'BPL / Priority Household'}</option>
                  <option value="apl">{lang === 'mr' ? 'APL / सामान्य' : 'APL / General'}</option>
                </select>
              </div>
              <div>
                <label className="block font-semibold mb-1">{lang === 'mr' ? '३. मुख्य गरज:' : '3. Primary Need:'}</label>
                <select value={need} onChange={(e) => setNeed(e.target.value)} className="w-full rounded-md border-outline">
                  <option value="solar">{lang === 'mr' ? 'शेती / सौर पंप' : 'Farming / Solar Pump'}</option>
                  <option value="housing">{lang === 'mr' ? 'घरकुल मदत' : 'House Construction'}</option>
                  <option value="education">{lang === 'mr' ? 'शिक्षण शिष्यवृत्ती' : 'Education Scholarship'}</option>
                </select>
              </div>
            </div>

            <button
              type="button"
              onClick={() => {
                const matched = matchEligibleSchemes(schemes, { occupation, category: householdCat, need });
                setMatchedIds(matched.map((m) => m.id));
                setCategory('All');
                setMatcherOpen(false);
              }}
              className="w-full py-2.5 rounded-md bg-primary text-on-primary font-semibold text-[14px]"
            >
              {lang === 'mr' ? 'पात्र योजना दाखवा →' : 'Show Matching Schemes →'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
