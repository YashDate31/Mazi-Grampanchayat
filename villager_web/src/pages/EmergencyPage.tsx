import React, { useMemo, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import type { EmergencyService } from '../types/database';

interface EmergencyPageProps {
  services: EmergencyService[];
}

const CAT_ICONS: Record<string, { icon: string; bg: string; fg: string }> = {
  'Govt Hospital': { icon: 'local_hospital', bg: 'bg-tile-rose', fg: 'text-tile-rose-accent' },
  Hospital: { icon: 'medical_services', bg: 'bg-tile-rose', fg: 'text-error' },
  Doctor: { icon: 'stethoscope', bg: 'bg-tile-mint', fg: 'text-primary' },
  Police: { icon: 'local_police', bg: 'bg-tile-sky', fg: 'text-info' },
  'Fire Brigade': { icon: 'local_fire_department', bg: 'bg-warning-container', fg: 'text-warning' },
  Ambulance: { icon: 'ambulance', bg: 'bg-tile-rose', fg: 'text-error' },
  'Disaster Helpline': { icon: 'sos', bg: 'bg-tile-amber', fg: 'text-tile-amber-accent' },
};

export const EmergencyPage: React.FC<EmergencyPageProps> = ({ services }) => {
  const { lang, t } = useLanguage();
  const [catFilter, setCatFilter] = useState('All');

  const categories = useMemo(() => {
    const uniq = Array.from(new Set(services.map((s) => s.category)));
    return ['All', ...uniq];
  }, [services]);

  const filtered = useMemo(
    () => (catFilter === 'All' ? services : services.filter((s) => s.category === catFilter)),
    [services, catFilter]
  );

  return (
    <div className="p-4 flex flex-col gap-3">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">{t('emergencyTitle')}</h1>
        <p className="text-[12px] text-on-surface-variant">{t('emergencySub')}</p>
      </div>

      {/* National Quick SOS Strip */}
      <div className="grid grid-cols-3 gap-2">
        {[
          { num: '108', mr: '१०८ रुग्णवाहिका', en: '108 Ambulance', color: 'bg-tile-rose text-error' },
          { num: '112', mr: '११२ पोलीस', en: '112 Police', color: 'bg-tile-sky text-info' },
          { num: '101', mr: '१०१ अग्निशमन', en: '101 Fire', color: 'bg-warning-container text-warning' },
        ].map((sos) => (
          <a
            key={sos.num}
            href={`tel:${sos.num}`}
            className={`rounded-xl p-2.5 text-center font-bold text-[12px] border border-outline flex flex-col items-center gap-0.5 ${sos.color}`}
          >
            <span className="material-symbols-outlined text-[20px]">call</span>
            <span>{lang === 'mr' ? sos.mr : sos.en}</span>
          </a>
        ))}
      </div>

      {/* Category Chips */}
      <div className="flex gap-1.5 overflow-x-auto no-scrollbar pb-1">
        {categories.map((cat) => (
          <button
            key={cat}
            type="button"
            onClick={() => setCatFilter(cat)}
            className={`px-3 py-1.5 rounded-full text-[11.5px] font-semibold whitespace-nowrap border ${
              catFilter === cat
                ? 'bg-primary text-on-primary border-primary'
                : 'bg-surface-container border-outline text-on-surface-variant'
            }`}
          >
            {cat === 'All' ? t('all') : cat}
          </button>
        ))}
      </div>

      {/* Live Admin-Managed Directory */}
      <div className="space-y-2.5">
        {filtered.map((s) => {
          const badge = CAT_ICONS[s.category] || CAT_ICONS.Hospital;
          return (
            <div key={s.id} className="bg-surface-container border border-outline rounded-xl p-3.5 space-y-2.5 shadow-sm">
              <div className="flex items-start gap-3">
                <div className={`w-10 h-10 rounded-full flex items-center justify-center shrink-0 ${badge.bg} ${badge.fg}`}>
                  <span className="material-symbols-outlined text-[20px]">{badge.icon}</span>
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-bold uppercase tracking-wide text-primary">{s.category}</span>
                    <span className="px-2 py-0.5 rounded-full bg-primary-container text-primary text-[10.5px] font-bold">
                      {s.availability}
                    </span>
                  </div>
                  <h2 className="text-[15px] font-bold text-on-surface mt-0.5">
                    {lang === 'mr' ? s.name_mr : s.name_en}
                  </h2>
                  {s.address && (
                    <div className="text-[12px] text-on-surface-variant">
                      📍 {s.address} {s.ward > 0 ? `• ${lang === 'mr' ? `वॉर्ड ${s.ward}` : `Ward ${s.ward}`}` : ''}
                    </div>
                  )}
                  {s.notes && <div className="text-[11.5px] text-muted mt-0.5">{s.notes}</div>}
                </div>
              </div>

              <div className="flex flex-wrap gap-2">
                <a
                  href={`tel:${s.contact_number}`}
                  className="flex-1 min-w-[130px] inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg bg-primary text-on-primary text-[12.5px] font-bold"
                >
                  <span className="material-symbols-outlined text-[16px]">call</span>
                  {s.contact_number}
                </a>
                {s.secondary_number && (
                  <a
                    href={`tel:${s.secondary_number}`}
                    className="flex-1 min-w-[130px] inline-flex items-center justify-center gap-1.5 py-2 px-3 rounded-lg bg-surface border border-outline text-on-surface text-[12.5px] font-semibold"
                  >
                    <span className="material-symbols-outlined text-[16px]">medical_information</span>
                    {s.secondary_number}
                  </a>
                )}
              </div>
            </div>
          );
        })}

        {filtered.length === 0 && (
          <div className="bg-surface-container border border-outline rounded-lg p-5 text-center text-[13px] text-muted">
            {lang === 'mr' ? 'या विभागात आपत्कालीन सेवा उपलब्ध नाही.' : 'No emergency services listed in this category.'}
          </div>
        )}
      </div>
    </div>
  );
};
