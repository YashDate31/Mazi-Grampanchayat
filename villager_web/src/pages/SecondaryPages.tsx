import React, { useEffect, useMemo, useState } from 'react';
import { StatusPill } from '../components/StatusPill';
import { useLanguage } from '../context/LanguageContext';
import { auditWorkQuality, createCertificateRequest, getCitizenProfile } from '../services/dataService';
import { readAndCompressAttachment } from '../utils/fileCompression';
import type {
  CertificateApplication,
  FinancialTransaction,
  GramSabhaMeeting,
  Notice,
  UploadedCertificateDoc,
  WasteSchedule,
  WorkItem,
} from '../types/database';

const CERT_DOC_REQUIREMENTS: Record<string, string[]> = {
  'रहिवासी दाखला (Residence)': ['रेशन कार्ड प्रत', 'वीज बिल / घरपट्टी पावती'],
  'जन्म दाखला (Birth Form 5)': ['रुग्णालय जन्म नोंद पावती', 'पालक ओळखपत्र प्रत'],
  'मृत्यू दाखला (Death Form 6)': ['रुग्णालय / वैद्यकीय मृत्यू अहवाल', 'अर्जदार ओळखपत्र प्रत'],
  'विवाह नोंदणी दाखला (Marriage)': ['विवाह पत्रिका / फोटो', 'वधू-वर व साक्षीदार ओळखपत्र प्रत'],
  'नमुना ८ अ मालमत्ता उतारा (Namuna 8A)': ['जुनी घरपट्टी पावती', 'मालमत्ता / ७/१२ उतारा'],
  'थकबाकी नसलेला दाखला (No Dues)': ['मागील कर पावती', 'ओळखपत्र प्रत'],
  'बांधकाम / नळ / वीज ना-हरकत (NOC)': ['नकाशा / जागा कागदपत्र', 'घरपट्टी थकबाकी नसलेली पावती'],
  'हयातीचा दाखला (Living Certificate)': ['स्वतःचा फोटो', 'पेन्शन / ओळखपत्र प्रत'],
  'उत्पन्न शिफारस दाखला (Income)': ['रेशन कार्ड प्रत', 'स्वयंघोषणा पत्र'],
};

/* ============================================================================
   1. CERTIFICATES APPLY & TRACKER (With Doc Upload + Official Signed PDF)
   ============================================================================ */
export const CertificatesPage: React.FC<{
  certificates: CertificateApplication[];
  onCertificateCreated: (c: CertificateApplication) => void;
}> = ({ certificates, onCertificateCreated }) => {
  const { lang, t } = useLanguage();
  const profile = getCitizenProfile();
  const certOptions = Object.keys(CERT_DOC_REQUIREMENTS);
  const [certType, setCertType] = useState(certOptions[0]);
  const [name, setName] = useState(profile.full_name);
  const [phone, setPhone] = useState(profile.phone);
  const [ward, setWard] = useState(profile.ward || 3);
  const [uploadedDocs, setUploadedDocs] = useState<UploadedCertificateDoc[]>([]);
  const [statusFilter, setStatusFilter] = useState<'All' | 'Pending' | 'Approved'>('All');
  const [submittedMsg, setSubmittedMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [submitting, setSubmitting] = useState(false);

  const requiredDocs = CERT_DOC_REQUIREMENTS[certType] || ['ओळखपत्र प्रत'];

  const handleApply = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg('');
    setSubmittedMsg('');
    if (!name.trim() || !phone.trim()) {
      setErrorMsg(lang === 'mr' ? 'कृपया नाव आणि मोबाईल नंबर भरा.' : 'Name and phone number are required.');
      return;
    }
    setSubmitting(true);
    try {
      const docCount = uploadedDocs.length;
      const item = await createCertificateRequest({
        applicant_name: name.trim(),
        applicant_phone: phone.trim(),
        ward,
        certificate_type: certType,
        docs: requiredDocs,
        uploaded_docs: uploadedDocs,
      });
      setUploadedDocs([]);
      onCertificateCreated(item);
      setSubmittedMsg(
        lang === 'mr'
          ? `अर्ज ${item.application_no} आणि ${docCount} कागदपत्रे यशस्वीपणे पाठवली!`
          : `Application ${item.application_no} submitted with ${docCount} doc(s)!`
      );
    } catch {
      setErrorMsg(
        lang === 'mr'
          ? 'अर्ज पाठवताना त्रुटी आली. कृपया पुन्हा प्रयत्न करा.'
          : 'Failed to submit application. Please try again.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  const filteredCerts = useMemo(() => {
    if (statusFilter === 'All') return certificates;
    if (statusFilter === 'Pending') return certificates.filter((c) => c.status === 'Pending' || c.status === 'Under Review');
    return certificates.filter((c) => c.status === 'Approved');
  }, [certificates, statusFilter]);

  return (
    <div className="p-4 flex flex-col gap-4">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">{t('certsTitle')}</h1>
        <p className="text-[12px] text-on-surface-variant">{t('certsSub')}</p>
      </div>

      <form onSubmit={(e) => void handleApply(e)} className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-3">
        <div className="text-[14px] font-bold text-on-surface">
          {lang === 'mr' ? 'नवीन दाखला अर्ज (कागदपत्रांसह)' : 'New Certificate Application (Upload Docs)'}
        </div>
        <select
          value={certType}
          onChange={(e) => setCertType(e.target.value)}
          className="w-full rounded-md border-outline text-[13.5px]"
        >
          {certOptions.map((opt) => (
            <option key={opt} value={opt}>
              {opt}
            </option>
          ))}
        </select>

        <div className="bg-surface rounded-md border border-outline-variant p-2.5 text-[11.5px] space-y-1">
          <div className="font-bold text-primary">
            {lang === 'mr' ? 'आवश्यक कागदपत्रे (फोटो/PDF जोडा):' : 'Required Supporting Documents:'}
          </div>
          <ul className="list-disc pl-4 text-on-surface-variant">
            {requiredDocs.map((d) => (
              <li key={d}>{d}</li>
            ))}
          </ul>
          <input
            type="file"
            multiple
            accept="image/*,application/pdf"
            onChange={async (e) => {
              setErrorMsg('');
              const files = Array.from(e.target.files || []);
              const loaded: UploadedCertificateDoc[] = [];
              for (const f of files) {
                const res = await readAndCompressAttachment(f, lang);
                if (res.error) {
                  setErrorMsg(res.error);
                  continue;
                }
                loaded.push({ name: f.name, data_url: res.dataUrl, status: 'Pending' as const });
              }
              if (loaded.length) {
                setUploadedDocs((prev) => [...prev, ...loaded]);
              }
            }}
            className="block w-full pt-1 text-[11.5px] text-on-surface-variant"
          />
          {uploadedDocs.length > 0 && (
            <div className="flex flex-wrap gap-1 pt-1">
              {uploadedDocs.map((doc, idx) => (
                <span key={`${doc.name}-${idx}`} className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-primary-container text-primary text-[10.5px] font-semibold">
                  <span className="material-symbols-outlined text-[12px]">attach_file</span>
                  {doc.name}
                </span>
              ))}
            </div>
          )}
        </div>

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
        <button
          type="submit"
          disabled={submitting}
          className="w-full py-2.5 rounded-md bg-primary text-on-primary font-semibold text-[13.5px] disabled:opacity-60"
        >
          {submitting ? '...' : t('submit')}
        </button>
        {errorMsg && <div className="text-[12.5px] font-semibold text-error">{errorMsg}</div>}
        {submittedMsg && <div className="text-[12.5px] font-semibold text-success">{submittedMsg}</div>}
      </form>

      <div className="space-y-2.5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-[15px] font-bold text-on-surface">
            {lang === 'mr' ? 'अर्जांची स्थिती व डाउनलोड' : 'Application Status & Downloads'}
          </h2>
          <div className="flex gap-1.5">
            {(['All', 'Pending', 'Approved'] as const).map((st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={`px-2.5 py-1 rounded-full text-[11px] font-semibold border ${
                  statusFilter === st ? 'bg-primary text-on-primary border-primary' : 'bg-surface-container border-outline text-on-surface-variant'
                }`}
              >
                {st === 'All' ? t('all') : st === 'Pending' ? t('pending') : t('resolved')}
              </button>
            ))}
          </div>
        </div>

        {filteredCerts.map((c) => (
          <div key={c.id} className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[12px] font-metric font-bold text-primary">{c.application_no}</span>
              <StatusPill status={c.status} />
            </div>
            <div className="text-[14.5px] font-semibold text-on-surface">{c.certificate_type}</div>
            <div className="text-[12px] text-on-surface-variant">
              {c.applicant_name} • {c.remarks}
            </div>
            {c.uploaded_docs && c.uploaded_docs.length > 0 && (
              <div className="flex flex-wrap gap-1">
                {c.uploaded_docs.map((d, idx) => (
                  <span key={`${d.name}-${idx}`} className="px-2 py-0.5 rounded bg-surface border border-outline text-[10.5px]">
                    📄 {d.name} ({d.status})
                  </span>
                ))}
              </div>
            )}
            {c.status === 'Approved' && c.issued_pdf_data_url && (
              <a
                href={c.issued_pdf_data_url}
                download={`${c.application_no}_Certificate.pdf`}
                className="inline-flex items-center justify-center gap-1.5 w-full py-2 rounded-lg bg-primary text-on-primary text-[12.5px] font-bold"
              >
                <span className="material-symbols-outlined text-[17px]">download</span>
                {lang === 'mr' ? 'अधिकृत डिजिटल दाखला PDF डाउनलोड करा' : 'Download Signed Certificate PDF'}
              </a>
            )}
          </div>
        ))}
        {filteredCerts.length === 0 && (
          <div className="bg-surface-container border border-outline rounded-lg p-5 text-center text-[13px] text-muted">
            {lang === 'mr' ? 'कोणताही दाखला अर्ज आढळला नाही.' : 'No certificate applications found.'}
          </div>
        )}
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
  initialWorkId?: string | null;
  onWorksUpdated?: (list: WorkItem[]) => void;
}> = ({ works, finance, initialWorkId, onWorksUpdated }) => {
  const { lang, t } = useLanguage();
  const [tab, setTab] = useState<'works' | 'finance'>('works');
  const [wardFilter, setWardFilter] = useState<number>(0);
  const [selectedWork, setSelectedWork] = useState<WorkItem | null>(null);
  const [auditedId, setAuditedId] = useState<string | null>(null);

  useEffect(() => {
    if (initialWorkId) {
      const match = works.find((w) => w.id === initialWorkId || w.work_code === initialWorkId);
      if (match) setSelectedWork(match);
    }
  }, [initialWorkId, works]);

  const received = finance.filter((f) => f.tx_type === 'income').reduce((a, b) => a + b.amount, 0);
  const spent = finance.filter((f) => f.tx_type === 'expense').reduce((a, b) => a + b.amount, 0);
  const pct = received > 0 ? Math.min(100, Math.round((spent / received) * 100)) : 0;

  const filteredWorks = useMemo(
    () => (wardFilter === 0 ? works : works.filter((w) => w.ward === wardFilter)),
    [works, wardFilter]
  );

  const expenseCategories = useMemo(() => {
    const map: Record<string, number> = {};
    for (const tx of finance) {
      if (tx.tx_type === 'expense') {
        map[tx.category] = (map[tx.category] || 0) + tx.amount;
      }
    }
    return Object.entries(map);
  }, [finance]);

  return (
    <div className="p-4 flex flex-col gap-3">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">{t('worksFinanceTitle')}</h1>
        <p className="text-[12px] text-on-surface-variant">{t('worksFinanceSub')}</p>
      </div>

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
          <div className="flex gap-1.5 overflow-x-auto no-scrollbar">
            {[0, 1, 2, 3, 4, 5, 6].map((w) => (
              <button
                key={w}
                type="button"
                onClick={() => setWardFilter(w)}
                className={`px-3 py-1 rounded-full text-[11.5px] font-semibold whitespace-nowrap border ${
                  wardFilter === w
                    ? 'bg-primary text-on-primary border-primary'
                    : 'bg-surface-container border-outline text-on-surface-variant'
                }`}
              >
                {w === 0 ? t('all') : `${lang === 'mr' ? 'वॉर्ड' : 'Ward'} ${w}`}
              </button>
            ))}
          </div>

          {filteredWorks.map((w) => (
            <button
              key={w.id}
              type="button"
              onClick={() => setSelectedWork(w)}
              className="w-full text-left bg-surface-container border border-outline rounded-lg p-3.5 space-y-2"
            >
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
            </button>
          ))}
        </div>
      ) : (
        <div className="space-y-3">
          {expenseCategories.length > 0 && (
            <div className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2">
              <div className="text-[13px] font-bold text-on-surface">
                {lang === 'mr' ? 'विभागनिहाय खर्च' : 'Category-wise Spending'}
              </div>
              {expenseCategories.map(([cat, amt]) => {
                const cPct = spent > 0 ? Math.round((amt / spent) * 100) : 0;
                return (
                  <div key={cat} className="space-y-1">
                    <div className="flex justify-between text-[12px]">
                      <span className="text-on-surface-variant">{cat}</span>
                      <span className="font-metric font-semibold">₹{(amt / 100000).toFixed(2)}L ({cPct}%)</span>
                    </div>
                    <div className="h-1.5 rounded-full bg-surface overflow-hidden">
                      <div className="h-full bg-primary rounded-full" style={{ width: `${cPct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}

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

      {selectedWork && (
        <div
          className="fixed inset-0 z-50 flex justify-center items-end bg-black/40"
          onClick={(e) => {
            if (e.target === e.currentTarget) setSelectedWork(null);
          }}
        >
          <div className="w-full max-w-[430px] bg-surface-container rounded-t-xl p-4 space-y-3">
            <div className="flex items-start justify-between">
              <div>
                <div className="text-[11px] font-metric text-muted">{selectedWork.work_code} • {selectedWork.department}</div>
                <h3 className="text-[16px] font-bold text-on-surface">
                  {lang === 'mr' ? selectedWork.title_mr : selectedWork.title_en}
                </h3>
              </div>
              <button type="button" aria-label={t('close')} onClick={() => setSelectedWork(null)} className="w-8 h-8 rounded-full bg-surface flex items-center justify-center">
                <span className="material-symbols-outlined text-[18px]">close</span>
              </button>
            </div>
            <img
              src={selectedWork.photo_urls[0] || '/images/road-work.svg'}
              alt={selectedWork.title_en}
              className="w-full h-36 object-cover rounded-lg border border-outline"
            />
            <div className="grid grid-cols-2 gap-2 text-[12.5px] bg-surface p-3 rounded-lg">
              <div><span className="text-muted">{lang === 'mr' ? 'अंदाजित खर्च:' : 'Est. Cost:'}</span> <b>₹{selectedWork.estimated_cost.toLocaleString()}</b></div>
              <div><span className="text-muted">{lang === 'mr' ? 'झालेला खर्च:' : 'Spent:'}</span> <b>₹{selectedWork.amount_spent.toLocaleString()}</b></div>
              <div><span className="text-muted">{lang === 'mr' ? 'कंत्राटदार:' : 'Contractor:'}</span> <b>{selectedWork.contractor_name || '-'}</b></div>
              <div><span className="text-muted">{lang === 'mr' ? 'मुदत:' : 'Target End:'}</span> <b>{selectedWork.expected_end_date}</b></div>
            </div>

            <div className="bg-surface rounded-lg p-3 space-y-2 border border-outline-variant">
              <div className="flex items-center justify-between text-[12px]">
                <span className="font-bold text-on-surface">{t('workAuditHeading')}</span>
                <span className="font-metric text-muted">
                  👍 {selectedWork.verified_votes || 0} • ⚠️ {selectedWork.flagged_votes || 0}
                </span>
              </div>
              {auditedId === selectedWork.id ? (
                <div className="text-[12px] text-success font-semibold">
                  {lang === 'mr' ? 'तुमचा नागरिक अभिप्राय नोंदवला!' : 'Your citizen audit vote was recorded!'}
                </div>
              ) : (
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={async () => {
                      const updated = await auditWorkQuality(selectedWork.id, true);
                      onWorksUpdated?.(updated);
                      setSelectedWork(updated.find((w) => w.id === selectedWork.id) || selectedWork);
                      setAuditedId(selectedWork.id);
                    }}
                    className="flex-1 py-2 rounded-lg bg-primary-container text-primary text-[12px] font-bold"
                  >
                    {t('workVerifyBtn')}
                  </button>
                  <button
                    type="button"
                    onClick={async () => {
                      const updated = await auditWorkQuality(selectedWork.id, false);
                      onWorksUpdated?.(updated);
                      setSelectedWork(updated.find((w) => w.id === selectedWork.id) || selectedWork);
                      setAuditedId(selectedWork.id);
                    }}
                    className="flex-1 py-2 rounded-lg bg-tile-rose text-error text-[12px] font-bold"
                  >
                    {t('workFlagBtn')}
                  </button>
                </div>
              )}
            </div>
          </div>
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
  const { lang, t } = useLanguage();
  return (
    <div className="p-4 flex flex-col gap-3">
      <h1 className="text-[20px] font-bold text-on-surface">{t('wasteTitle')}</h1>
      {schedules.map((s) => (
        <div key={s.id} className="bg-surface-container border border-outline rounded-lg p-3.5 flex items-center justify-between gap-2">
          <div>
            <div className="text-[14.5px] font-bold text-on-surface">
              {lang === 'mr' ? 'वॉर्ड' : 'Ward'} {s.ward} — {s.area_name}
            </div>
            <div className="text-[12px] text-on-surface-variant">🕒 {s.collection_time} • {s.assigned_worker} ({s.vehicle_number})</div>
          </div>
          <StatusPill status={s.status} />
        </div>
      ))}
    </div>
  );
};
