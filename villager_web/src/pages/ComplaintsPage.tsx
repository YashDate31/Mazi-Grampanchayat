import React, { useEffect, useMemo, useState } from 'react';
import { ComplaintDetailModal } from '../components/ComplaintDetailModal';
import { ComplaintWizardModal } from '../components/ComplaintWizardModal';
import { StatusPill } from '../components/StatusPill';
import { useLanguage } from '../context/LanguageContext';
import {
  getCitizenProfile,
  saveComplaintFeedback,
  verifyComplaintResolution,
} from '../services/dataService';
import type { Complaint, ComplaintStatus } from '../types/database';

interface ComplaintsPageProps {
  complaints: Complaint[];
  initialSearch?: string;
  helplinePhone?: string;
  onComplaintAdded: (c: Complaint) => void;
  onComplaintsUpdated: (list: Complaint[]) => void;
}

export const ComplaintsPage: React.FC<ComplaintsPageProps> = ({
  complaints,
  initialSearch = '',
  helplinePhone,
  onComplaintAdded,
  onComplaintsUpdated,
}) => {
  const { lang, t } = useLanguage();
  const [statusFilter, setStatusFilter] = useState<'All' | 'Mine' | ComplaintStatus>('All');
  const [search, setSearch] = useState(initialSearch);
  const [wizardOpen, setWizardOpen] = useState(false);
  const [selected, setSelected] = useState<Complaint | null>(null);

  useEffect(() => {
    setSearch(initialSearch);
  }, [initialSearch]);

  const citizenPhone = getCitizenProfile().phone.replace(/\D/g, '').slice(-10);
  const isMine = (raw: string) => citizenPhone.length >= 10 && raw.replace(/\D/g, '').endsWith(citizenPhone);

  const counts = useMemo(() => {
    return {
      All: complaints.length,
      Mine: complaints.filter((c) => isMine(c.citizen_phone)).length,
      Pending: complaints.filter((c) => c.status === 'Pending').length,
      'In Progress': complaints.filter((c) => c.status === 'In Progress').length,
      Resolved: complaints.filter((c) => c.status === 'Resolved').length,
    };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [complaints, citizenPhone]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return complaints.filter((c) => {
      if (statusFilter === 'Mine') {
        if (!isMine(c.citizen_phone)) return false;
      } else if (statusFilter !== 'All' && c.status !== statusFilter) {
        return false;
      }
      if (!q) return true;
      return (
        c.ticket_number.toLowerCase().includes(q) ||
        c.title.toLowerCase().includes(q) ||
        c.title_mr.toLowerCase().includes(q) ||
        c.location_text.toLowerCase().includes(q)
      );
    });
  }, [complaints, statusFilter, search, citizenPhone]);

  const chips: Array<{ id: 'All' | 'Mine' | ComplaintStatus; label: string; count: number }> = [
    { id: 'All', label: t('all'), count: counts.All },
    { id: 'Mine', label: lang === 'mr' ? 'माझ्या' : 'Mine', count: counts.Mine },
    { id: 'Pending', label: t('pending'), count: counts.Pending },
    { id: 'In Progress', label: t('inProgress'), count: counts['In Progress'] },
    { id: 'Resolved', label: t('resolved'), count: counts.Resolved },
  ];

  return (
    <div className="p-4 flex flex-col gap-3">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h1 className="text-[20px] font-bold text-on-surface">{t('complaintsTitle')}</h1>
          <p className="text-[12px] text-on-surface-variant">{t('complaintsSub')}</p>
        </div>
        <button
          type="button"
          onClick={() => setWizardOpen(true)}
          className="px-3.5 py-2 rounded-full bg-primary text-on-primary text-[12.5px] font-semibold shrink-0 shadow-sm hover:bg-primary-dark"
        >
          {t('newComplaint')}
        </button>
      </div>

      <div className="flex gap-2 overflow-x-auto no-scrollbar py-0.5">
        {chips.map((ch) => {
          const active = statusFilter === ch.id;
          return (
            <button
              key={ch.id}
              type="button"
              onClick={() => setStatusFilter(ch.id)}
              className={`px-3 py-1.5 rounded-full text-[12px] font-semibold whitespace-nowrap border transition-colors ${
                active
                  ? 'bg-primary text-on-primary border-primary'
                  : 'bg-surface-container text-on-surface-variant border-outline'
              }`}
            >
              {ch.label} ({ch.count})
            </button>
          );
        })}
      </div>

      <div className="flex items-center gap-2 px-3.5 py-2 rounded-full bg-surface-container border border-outline">
        <span className="material-symbols-outlined text-muted text-[18px]">search</span>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={t('complaintSearch')}
          className="w-full bg-transparent border-0 p-0 text-[13.5px] focus:ring-0"
        />
        {search && (
          <button
            type="button"
            onClick={() => setSearch('')}
            className="text-[11px] font-semibold text-primary shrink-0"
          >
            {lang === 'mr' ? 'साफ करा' : 'Clear'}
          </button>
        )}
      </div>

      <div className="flex flex-col gap-2.5">
        {filtered.map((c) => (
          <button
            key={c.id}
            type="button"
            onClick={() => setSelected(c)}
            className="text-left bg-surface-container border border-outline rounded-lg p-3 shadow-sm flex items-center gap-3 active:scale-[0.99] transition-transform"
          >
            <img
              src={c.photo_urls[0] || '/images/road-work.svg'}
              alt={c.title}
              className="w-16 h-16 rounded-md object-cover shrink-0 border border-outline bg-surface"
            />
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between gap-2 mb-0.5">
                <span className="text-[11px] font-metric text-muted">{c.ticket_number}</span>
                <StatusPill status={c.status} />
              </div>
              <h3 className="text-[14.5px] font-semibold text-on-surface truncate">
                {lang === 'mr' ? c.title_mr : c.title}
              </h3>
              <div className="text-[12px] text-on-surface-variant flex items-center gap-1 mt-0.5">
                <span className="material-symbols-outlined text-[14px] text-muted">location_on</span>
                <span className="truncate">{c.location_text}</span>
              </div>
              <div className="text-[11px] text-muted mt-0.5">{c.created_at.slice(0, 10)}</div>
            </div>
            <span className="material-symbols-outlined text-muted text-[20px] shrink-0">chevron_right</span>
          </button>
        ))}

        {filtered.length === 0 && (
          <div className="bg-surface-container border border-outline rounded-lg p-6 text-center text-[13px] text-muted space-y-2">
            <div>{lang === 'mr' ? 'कोणतीही तक्रार आढळली नाही.' : 'No complaints match your filter.'}</div>
            {(search || statusFilter !== 'All') && (
              <button
                type="button"
                onClick={() => {
                  setSearch('');
                  setStatusFilter('All');
                }}
                className="px-3 py-1 rounded-full bg-primary-container text-primary text-[12px] font-semibold"
              >
                {lang === 'mr' ? 'सर्व पहा' : 'Reset Filters'}
              </button>
            )}
          </div>
        )}
      </div>

      <ComplaintWizardModal
        open={wizardOpen}
        onClose={() => setWizardOpen(false)}
        onCreated={onComplaintAdded}
      />

      <ComplaintDetailModal
        complaint={selected}
        helplinePhone={helplinePhone}
        onClose={() => setSelected(null)}
        onSubmitFeedback={async (cid, rating, fb) => {
          const updated = await saveComplaintFeedback(cid, rating, fb);
          onComplaintsUpdated(updated);
          setSelected(updated.find((x) => x.id === cid) || null);
        }}
        onVerifyResolution={async (cid, confirmed, note) => {
          const updated = await verifyComplaintResolution(cid, confirmed, note);
          onComplaintsUpdated(updated);
          setSelected(updated.find((x) => x.id === cid) || null);
        }}
      />
    </div>
  );
};
