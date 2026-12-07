import React, { useState } from 'react';
import { StatusPill } from '../components/StatusPill';
import { useLanguage } from '../context/LanguageContext';
import { createCertificateRequest, getCitizenProfile } from '../services/dataService';
import type {
  CertificateApplication,
  FinancialTransaction,
  GramSabhaMeeting,
  Notice,
  WasteSchedule,
  WorkItem,
} from '../types/database';

/* ============================================================================
   1. CERTIFICATES APPLY & TRACKER
   ============================================================================ */
export const CertificatesPage: React.FC<{
  certificates: CertificateApplication[];
  onCertificateCreated: (c: CertificateApplication) => void;
}> = ({ certificates, onCertificateCreated }) => {
  const { lang, t } = useLanguage();
  const profile = getCitizenProfile();
  const [certType, setCertType] = useState('रहिवासी दाखला (Residence)');
  const [name, setName] = useState(profile.full_name);
  const [phone, setPhone] = useState(profile.phone);
  const [ward, setWard] = useState(profile.ward || 3);
  const [submittedMsg, setSubmittedMsg] = useState('');

  const handleApply = (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim() || !phone.trim()) return;
    const item = createCertificateRequest({
      applicant_name: name.trim(),
      applicant_phone: phone.trim(),
      ward,
      certificate_type: certType,
      docs: ['रेशन कार्ड प्रत', 'रहिवास पुरावा'],
    });
    onCertificateCreated(item);
    setSubmittedMsg(
      lang === 'mr'
        ? `अर्ज ${item.application_no} यशस्वीपणे नोंदवला गेला!`
        : `Application ${item.application_no} submitted!`
    );
  };

  return (
    <div className="p-4 flex flex-col gap-4">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">{t('certsTitle')}</h1>
        <p className="text-[12px] text-on-surface-variant">{t('certsSub')}</p>
      </div>

      {/* Application Form */}
      <form onSubmit={handleApply} className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-3">
        <div className="text-[14px] font-bold text-on-surface">
          {lang === 'mr' ? 'नवीन दाखला अर्ज' : 'New Certificate Application'}
        </div>
        <select
          value={certType}
          onChange={(e) => setCertType(e.target.value)}
          className="w-full rounded-md border-outline text-[13.5px]"
        >
          <option>रहिवासी दाखला (Residence)</option>
          <option>जन्म दाखला (Birth)</option>
          <option>मृत्यू दाखला (Death)</option>
          <option>उत्पन्नाचा दाखला (Income)</option>
          <option>विवाह नोंदणी दाखला (Marriage)</option>
        </select>
        <div className="grid grid-cols-2 gap-2">
          <input
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={lang === 'mr' ? 'अर्जदाराचे नाव' : 'Applicant Name'}
            className="rounded-md border-outline text-[13px]"
          />
          <input
            type="tel"
            value={phone}
            onChange={(e) => setPhone(e.target.value)}
            placeholder="+91 98..."
            className="rounded-md border-outline text-[13px]"
          />
        </div>
        <select
          value={ward}
          onChange={(e) => setWard(Number(e.target.value))}
          className="w-full rounded-md border-outline text-[13px]"
        >
          {[1, 2, 3, 4, 5, 6].map((w) => (
            <option key={w} value={w}>
              {lang === 'mr' ? `वॉर्ड ${w}` : `Ward ${w}`}
            </option>
          ))}
        </select>
        <p className="text-[11px] text-muted">
          {lang === 'mr'
            ? 'कागदपत्र पडताळणी पंचायत कार्यालयात केली जाईल (येथे ID नंबर टाकण्याची गरज नाही).'
            : 'Documents are verified at the Panchayat counter — no ID numbers required here.'}
        </p>
        <button type="submit" className="w-full py-2.5 rounded-md bg-primary text-on-primary font-semibold text-[13.5px]">
          {t('submit')}
        </button>
        {submittedMsg && <div className="text-[12.5px] font-semibold text-success">{submittedMsg}</div>}
      </form>

      {/* Application Status List */}
      <div className="space-y-2">
        <h2 className="text-[15px] font-bold text-on-surface">
          {lang === 'mr' ? 'माझ्या अर्जांची स्थिती' : 'Application Status'}
        </h2>
        {certificates.map((c) => (
          <div key={c.id} className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[12px] font-metric font-bold text-primary">{c.application_no}</span>
              <StatusPill status={c.status} />
            </div>
            <div className="text-[14.5px] font-semibold text-on-surface">{c.certificate_type}</div>
            <div className="text-[12px] text-on-surface-variant">
              {c.applicant_name} • {c.remarks}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

/* ============================================================================
   2. FUNDS TRANSPARENCY & DEVELOPMENT WORKS
   ============================================================================ */
export const WorksFinancePage: React.FC<{
  works: WorkItem[];
  finance: FinancialTransaction[];
}> = ({ works, finance }) => {
  const { lang, t } = useLanguage();
  const [tab, setTab] = useState<'works' | 'finance'>('works');

  const received = finance.filter((f) => f.tx_type === 'income').reduce((a, b) => a + b.amount, 0);
  const spent = finance.filter((f) => f.tx_type === 'expense').reduce((a, b) => a + b.amount, 0);
  const pct = received > 0 ? Math.min(100, Math.round((spent / received) * 100)) : 0;

  return (
    <div className="p-4 flex flex-col gap-3">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">{t('worksFinanceTitle')}</h1>
        <p className="text-[12px] text-on-surface-variant">{t('worksFinanceSub')}</p>
      </div>

      {/* Budget Summary */}
      <div className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2.5">
        <div className="grid grid-cols-3 gap-2 text-center">
          <div className="bg-primary-container rounded-md p-2">
            <div className="text-[10.5px] text-on-surface-variant">{t('receivedLabel')}</div>
            <div className="text-[14px] font-metric font-bold text-primary">₹{(received / 100000).toFixed(2)}L</div>
          </div>
          <div className="bg-tile-rose rounded-md p-2">
            <div className="text-[10.5px] text-on-surface-variant">{t('spentLabel')}</div>
            <div className="text-[14px] font-metric font-bold text-error">₹{(spent / 100000).toFixed(2)}L</div>
          </div>
          <div className="bg-tile-sky rounded-md p-2">
            <div className="text-[10.5px] text-on-surface-variant">{lang === 'mr' ? 'शिल्लक' : 'Balance'}</div>
            <div className="text-[14px] font-metric font-bold text-info">₹{((received - spent) / 100000).toFixed(2)}L</div>
          </div>
        </div>
        <div className="w-full h-2.5 rounded-full bg-surface overflow-hidden">
          <div className="h-full bg-primary rounded-full" style={{ width: `${pct}%` }} />
        </div>
      </div>

      {/* Switch Tabs */}
      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={() => setTab('works')}
          className={`py-2 rounded-md text-[13px] font-semibold border ${
            tab === 'works' ? 'bg-primary text-on-primary border-primary' : 'bg-surface-container border-outline text-on-surface-variant'
          }`}
        >
          {t('worksHeading')} ({works.length})
        </button>
        <button
          type="button"
          onClick={() => setTab('finance')}
          className={`py-2 rounded-md text-[13px] font-semibold border ${
            tab === 'finance' ? 'bg-primary text-on-primary border-primary' : 'bg-surface-container border-outline text-on-surface-variant'
          }`}
        >
          {t('budgetHeading')} ({finance.length})
        </button>
      </div>

      {tab === 'works' ? (
        <div className="space-y-2.5">
          {works.map((w) => (
            <div key={w.id} className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[11px] font-metric text-muted">{w.work_code} • Ward {w.ward}</div>
                  <h3 className="text-[14.5px] font-bold text-on-surface">
                    {lang === 'mr' ? w.title_mr : w.title_en}
                  </h3>
                </div>
                <StatusPill status={w.status} />
              </div>
              <div className="flex items-center gap-2">
                <div className="flex-1 h-2 rounded-full bg-surface overflow-hidden">
                  <div
                    className={`h-full rounded-full ${w.status === 'Delayed' ? 'bg-error' : 'bg-primary'}`}
                    style={{ width: `${w.progress_percent}%` }}
                  />
                </div>
                <span className="text-[12px] font-metric font-bold">{w.progress_percent}%</span>
              </div>
              <div className="flex items-center justify-between text-[12px] text-on-surface-variant">
                <span>₹{(w.estimated_cost / 100000).toFixed(2)} {lang === 'mr' ? 'लाख' : 'Lakh'}</span>
                <span>{w.contractor_name}</span>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="space-y-2">
          {finance.map((tx) => (
            <div key={tx.id} className="bg-surface-container border border-outline rounded-lg p-3 flex items-center justify-between gap-2">
              <div className="min-w-0">
                <div className="text-[13.5px] font-semibold text-on-surface truncate">
                  {lang === 'mr' ? tx.title_mr : tx.title}
                </div>
                <div className="text-[11.5px] text-muted">{tx.category} • {tx.tx_date}</div>
              </div>
              <div className={`text-[14px] font-metric font-bold shrink-0 ${tx.tx_type === 'income' ? 'text-success' : 'text-error'}`}>
                {tx.tx_type === 'income' ? '+' : '-'}₹{(tx.amount / 100000).toFixed(2)}L
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

/* ============================================================================
   3. NOTICES, GRAM SABHA & WASTE PAGES
   ============================================================================ */
export const NoticesPage: React.FC<{ notices: Notice[] }> = ({ notices }) => {
  const { lang, t } = useLanguage();
  return (
    <div className="p-4 flex flex-col gap-3">
      <h1 className="text-[20px] font-bold text-on-surface">{t('noticesHeading')}</h1>
      {notices.map((n) => (
        <div key={n.id} className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-1.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[11px] font-semibold text-primary">{n.target_audience}</span>
            {n.is_urgent && <StatusPill status="Urgent" />}
          </div>
          <h3 className="text-[15px] font-bold text-on-surface">{lang === 'mr' ? n.title_mr : n.title_en}</h3>
          <p className="text-[13px] text-on-surface-variant">{lang === 'mr' ? n.body_mr : n.body_en}</p>
        </div>
      ))}
    </div>
  );
};

export const GramSabhaPage: React.FC<{ meetings: GramSabhaMeeting[] }> = ({ meetings }) => {
  const { lang, t } = useLanguage();
  return (
    <div className="p-4 flex flex-col gap-3">
      <h1 className="text-[20px] font-bold text-on-surface">{t('sabhaTitle')}</h1>
      {meetings.map((m) => (
        <div key={m.id} className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2">
          <div className="flex items-start justify-between gap-2">
            <h3 className="text-[15px] font-bold text-on-surface">{lang === 'mr' ? m.title_mr : m.title_en}</h3>
            <StatusPill status={m.is_past ? 'Completed' : 'Pending'} />
          </div>
          <div className="text-[12px] text-on-surface-variant">
            📅 {m.meeting_date.slice(0, 10)} • 📍 {m.venue}
          </div>
          <div className="text-[12.5px] text-on-surface">
            <b>{lang === 'mr' ? 'अजेंडा:' : 'Agenda:'}</b> {m.agenda_items.join(' • ')}
          </div>
          {m.resolutions_summary && (
            <div className="bg-primary-container rounded-md p-2.5 text-[12.5px] text-primary-dark">
              <b>{lang === 'mr' ? 'मंजूर निर्णय:' : 'Resolutions:'}</b> {m.resolutions_summary}
            </div>
          )}
        </div>
      ))}
    </div>
  );
};

export const WastePage: React.FC<{ schedules: WasteSchedule[] }> = ({ schedules }) => {
  const { t } = useLanguage();
  return (
    <div className="p-4 flex flex-col gap-3">
      <h1 className="text-[20px] font-bold text-on-surface">{t('wasteTitle')}</h1>
      {schedules.map((s) => (
        <div key={s.id} className="bg-surface-container border border-outline rounded-lg p-3.5 flex items-center justify-between gap-2">
          <div>
            <div className="text-[14.5px] font-bold text-on-surface">वॉर्ड {s.ward} — {s.area_name}</div>
            <div className="text-[12px] text-on-surface-variant">🕒 {s.collection_time} • {s.assigned_worker} ({s.vehicle_number})</div>
          </div>
          <StatusPill status={s.status} />
        </div>
      ))}
    </div>
  );
};
