import React, { useEffect, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { submitTaxUpiPayment, verifyDocumentToken } from '../services/dataService';
import type { TaxAssessment, VerificationRecord } from '../types/database';

interface VerifyPageProps {
  initialToken?: string | null;
  onBack?: () => void;
}

export const VerifyPage: React.FC<VerifyPageProps> = ({ initialToken, onBack }) => {
  const { lang } = useLanguage();
  const [token, setToken] = useState(initialToken || '');
  const [loading, setLoading] = useState(false);
  const [checked, setChecked] = useState(false);
  const [record, setRecord] = useState<VerificationRecord | null>(null);

  const runVerify = async (raw: string) => {
    const clean = raw.trim();
    if (!clean) return;
    setLoading(true);
    setChecked(false);
    try {
      const res = await verifyDocumentToken(clean);
      setRecord(res);
    } finally {
      setLoading(false);
      setChecked(true);
    }
  };

  useEffect(() => {
    if (initialToken) {
      setToken(initialToken);
      void runVerify(initialToken);
    }
  }, [initialToken]);

  return (
    <div className="p-4 flex flex-col gap-3 max-w-lg mx-auto">
      {onBack && (
        <button
          type="button"
          onClick={onBack}
          className="self-start inline-flex items-center gap-1 text-[13px] font-bold text-primary"
        >
          <span className="material-symbols-outlined text-[18px]">arrow_back</span>
          {lang === 'mr' ? 'पोर्टलवर परत जा' : 'Back to Portal'}
        </button>
      )}

      <div className="bg-primary text-on-primary rounded-xl p-4 shadow-sm">
        <div className="flex items-center gap-2 text-[17px] font-bold">
          <span className="material-symbols-outlined text-[24px]">verified_user</span>
          {lang === 'mr' ? 'अधिकृत दस्तऐवज QR / हॅश पडताळणी' : 'Official Document & QR Verification'}
        </div>
        <p className="text-[12px] opacity-90 mt-1">
          {lang === 'mr'
            ? 'दाखला क्रमांक, ई-स्वाक्षरी हॅश किंवा घरपट्टी पावती क्रमांक तपासा (लॉगिन शिवाय).'
            : 'Verify any Grampanchayat Certificate, E-Signed PDF, or Tax Receipt against the live register.'}
        </p>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void runVerify(token);
        }}
        className="bg-surface-container border border-outline rounded-xl p-3.5 flex flex-col gap-2.5"
      >
        <label className="text-[12px] font-semibold text-on-surface-variant">
          {lang === 'mr' ? 'प्रमाणपत्र / अर्ज क्रमांक किंवा Hash Token:' : 'Certificate / Application No or Hash Token:'}
        </label>
        <div className="flex gap-2">
          <input
            type="text"
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="e.g. BC2026-046 or SIGN2026-001 or TAX2026-001"
            className="flex-1 rounded-lg border border-outline bg-surface px-3 py-2 text-[13.5px]"
          />
          <button
            type="submit"
            disabled={loading || !token.trim()}
            className="px-4 py-2 rounded-lg bg-primary text-on-primary text-[13px] font-bold disabled:opacity-60"
          >
            {loading ? '...' : lang === 'mr' ? 'तपासा' : 'Verify'}
          </button>
        </div>
        <div className="flex flex-wrap gap-1.5 text-[11px]">
          {['BC2026-046', 'SIGN2026-001', 'TAX2026-001'].map((sample) => (
            <button
              key={sample}
              type="button"
              onClick={() => {
                setToken(sample);
                void runVerify(sample);
              }}
              className="px-2 py-0.5 rounded-full bg-surface border border-outline text-primary font-semibold"
            >
              {sample}
            </button>
          ))}
        </div>
      </form>

      {checked && record && (
        <div className="bg-emerald-50 border-2 border-emerald-600 rounded-xl p-4 space-y-2.5 shadow-xs">
          <div className="flex items-center gap-2 text-emerald-900 font-bold text-[15px]">
            <span className="material-symbols-outlined ms-filled text-emerald-700 text-[24px]">verified</span>
            {lang === 'mr' ? 'अधिकृत प्रमाणित नोंदीशी जुळते' : 'VERIFIED OFFICIAL RECORD'}
          </div>
          <div className="grid grid-cols-2 gap-2 text-[12.5px] bg-white/80 rounded-lg p-3 border border-emerald-200">
            <div>
              <div className="text-muted text-[11px]">{lang === 'mr' ? 'दस्तऐवज प्रकार' : 'Document Type'}</div>
              <div className="font-bold text-on-surface">{record.kind}</div>
            </div>
            <div>
              <div className="text-muted text-[11px]">{lang === 'mr' ? 'संदर्भ क्रमांक' : 'Reference No'}</div>
              <div className="font-bold font-metric text-primary">{record.ref_no}</div>
            </div>
            <div>
              <div className="text-muted text-[11px]">{lang === 'mr' ? 'धारकाचे नाव' : 'Holder Name'}</div>
              <div className="font-bold text-on-surface">{record.holder_name}</div>
            </div>
            <div>
              <div className="text-muted text-[11px]">{lang === 'mr' ? 'प्रभाग / स्थिती' : 'Ward / Status'}</div>
              <div className="font-bold text-on-surface">
                Ward {record.ward} • {record.status}
              </div>
            </div>
            <div className="col-span-2">
              <div className="text-muted text-[11px]">{lang === 'mr' ? 'विषय / प्रमाणपत्र' : 'Title'}</div>
              <div className="font-semibold text-on-surface">{record.title}</div>
            </div>
            <div>
              <div className="text-muted text-[11px]">{lang === 'mr' ? 'स्वाक्षरी अधिकारी' : 'Verified By'}</div>
              <div className="font-semibold text-on-surface">{record.verified_by}</div>
            </div>
            <div>
              <div className="text-muted text-[11px]">Hash / Token</div>
              <div className="font-mono text-[11px] text-on-surface-variant break-all">{record.hash_token}</div>
            </div>
          </div>
          <div className="flex items-center gap-1.5 text-[11px] text-emerald-800 font-medium">
            <span className="material-symbols-outlined text-[15px]">account_balance</span>
            <span>{record.village} • {lang === 'mr' ? 'जारी दिनांक:' : 'Issued:'} {record.issued_at.slice(0, 10)}</span>
          </div>
        </div>
      )}

      {checked && !record && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-center space-y-1">
          <div className="inline-flex items-center gap-1.5 text-error font-bold text-[14px]">
            <span className="material-symbols-outlined text-[18px]">error</span>
            {lang === 'mr' ? 'नोंद सापडली नाही' : 'No Matching Record Found'}
          </div>
          <p className="text-[12px] text-on-surface-variant">
            {lang === 'mr'
              ? 'कृपया दाखला क्रमांक किंवा QR हॅश पुन्हा तपासा.'
              : 'Please double-check the Certificate ID, Receipt No, or Hash token.'}
          </p>
        </div>
      )}
    </div>
  );
};

interface TaxPaymentPageProps {
  assessments: TaxAssessment[];
  officeUpiId: string;
  villageName: string;
  onUpdated: (updated: TaxAssessment) => void;
  onVerifyReceipt: (receiptNo: string) => void;
}

export const TaxPaymentPage: React.FC<TaxPaymentPageProps> = ({
  assessments,
  officeUpiId,
  villageName,
  onUpdated,
  onVerifyReceipt,
}) => {
  const { lang } = useLanguage();
  const [search, setSearch] = useState('');
  const [activeTax, setActiveTax] = useState<TaxAssessment | null>(null);
  const [utrInput, setUtrInput] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [msg, setMsg] = useState('');
  const [errorMsg, setErrorMsg] = useState('');
  const [copiedUpi, setCopiedUpi] = useState(false);

  const filtered = assessments.filter((t) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      t.property_no.toLowerCase().includes(q) ||
      t.owner_name.toLowerCase().includes(q) ||
      t.owner_phone.toLowerCase().includes(q)
    );
  });

  const handleCopyUpi = async () => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(officeUpiId);
      } else {
        const ta = document.createElement('textarea');
        ta.value = officeUpiId;
        document.body.appendChild(ta);
        ta.select();
        document.execCommand('copy');
        document.body.removeChild(ta);
      }
      setCopiedUpi(true);
      window.setTimeout(() => setCopiedUpi(false), 2000);
    } catch {
      setErrorMsg(lang === 'mr' ? 'UPI ID कॉपी करता आला नाही.' : 'Could not copy UPI ID. Please copy it manually.');
    }
  };

  const handleSubmitUtr = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeTax || !utrInput.trim()) return;
    setErrorMsg('');
    setSubmitting(true);
    try {
      const total = Number(activeTax.house_tax) + Number(activeTax.water_tax);
      const updated = await submitTaxUpiPayment(activeTax.id, total, utrInput.trim());
      onUpdated(updated);
      setActiveTax(null);
      setUtrInput('');
      setMsg(
        lang === 'mr'
          ? 'UPI UTR संदर्भ नोंदवला आहे ✓ ग्रामसेवक पडताळणीनंतर पावती तयार होईल.'
          : 'UPI UTR submitted ✓ Official PDF receipt unlocks after clerk verification.'
      );
      setTimeout(() => setMsg(''), 4000);
    } catch {
      setErrorMsg(
        lang === 'mr'
          ? 'UPI संदर्भ पाठवता आला नाही. कृपया पुन्हा प्रयत्न करा.'
          : 'Failed to submit UPI reference. Please try again.'
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="p-4 flex flex-col gap-3">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">
          {lang === 'mr' ? 'घरपट्टी व पाणीपट्टी भरणा (UPI)' : 'House & Water Tax Ledger (UPI)'}
        </h1>
        <p className="text-[12px] text-on-surface-variant">
          {lang === 'mr'
            ? 'तुमचा मिळकत क्रमांक शोधा, ग्रामपंचायत UPI वर रक्कम भरा आणि डिजिटल पावती मिळवा.'
            : 'Search your Property No, pay via Panchayat UPI ID, submit UTR ref, and download receipt PDF.'}
        </p>
      </div>

      <div className="bg-primary-container border border-outline rounded-lg p-3 flex items-center justify-between gap-2 text-[12.5px]">
        <div>
          <div className="text-muted text-[11px]">
            {lang === 'mr' ? 'अधिकृत ग्रामपंचायत UPI ID:' : 'Official Panchayat UPI ID:'}
          </div>
          <div className="font-bold font-mono text-primary">{officeUpiId}</div>
        </div>
        <button
          type="button"
          onClick={() => void handleCopyUpi()}
          className="px-3 py-1.5 rounded-md bg-primary text-on-primary text-[11.5px] font-bold"
        >
          {copiedUpi
            ? lang === 'mr' ? 'कॉपी झाले ✓' : 'Copied ✓'
            : lang === 'mr' ? 'UPI कॉपी करा' : 'Copy UPI'}
        </button>
      </div>

      <input
        type="search"
        value={search}
        onChange={(e) => setSearch(e.target.value)}
        placeholder={lang === 'mr' ? 'मिळकत क्र. (GP-H-101) किंवा घरमालकाचे नाव शोधा...' : 'Search Property No (GP-H-101) or Owner Name...'}
        className="rounded-lg border border-outline bg-surface px-3 py-2 text-[13.5px]"
      />

      {errorMsg && (
        <div className="bg-tile-rose border border-error/40 text-error rounded-lg p-2.5 text-[12.5px] font-semibold">
          {errorMsg}
        </div>
      )}

      {msg && (
        <div className="bg-emerald-50 border border-emerald-300 text-emerald-800 rounded-lg p-2.5 text-[12.5px] font-semibold">
          {msg}
        </div>
      )}

      {activeTax && (
        <form onSubmit={(e) => void handleSubmitUtr(e)} className="bg-surface-container border-2 border-primary rounded-xl p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="font-bold text-[15px] text-on-surface">
              {activeTax.property_no} — ₹{Number(activeTax.house_tax) + Number(activeTax.water_tax)}
            </div>
            <button
              type="button"
              onClick={() => setActiveTax(null)}
              className="text-[12px] text-muted font-bold"
            >
              ✕
            </button>
          </div>
          <div className="text-[12px] text-on-surface-variant">
            {lang === 'mr'
              ? `१. खालील बटनाने किंवा UPI ID (${officeUpiId}) वर ₹${Number(activeTax.house_tax) + Number(activeTax.water_tax)} भरा.`
              : `1. Pay ₹${Number(activeTax.house_tax) + Number(activeTax.water_tax)} to ${officeUpiId} using any UPI app.`}
          </div>
          <a
            href={`upi://pay?pa=${encodeURIComponent(officeUpiId)}&pn=${encodeURIComponent(villageName)}&am=${Number(activeTax.house_tax) + Number(activeTax.water_tax)}&cu=INR&tn=${encodeURIComponent(`Tax ${activeTax.property_no}`)}`}
            className="flex items-center justify-center gap-1.5 py-2 rounded-lg bg-emerald-800 text-white text-[13px] font-bold"
          >
            <span className="material-symbols-outlined text-[18px]">qr_code_2</span>
            {lang === 'mr' ? 'UPI ॲप उघडा (GPay / PhonePe)' : 'Open UPI App (GPay / PhonePe)'}
          </a>
          <div className="space-y-1">
            <label className="text-[12px] font-semibold text-on-surface-variant">
              {lang === 'mr' ? '२. UPI व्यवहार क्रमांक (12-अंकी UTR Reference) *:' : '2. Enter UPI UTR / Transaction Reference *:'}
            </label>
            <input
              type="text"
              required
              value={utrInput}
              onChange={(e) => setUtrInput(e.target.value)}
              placeholder="e.g. UPI429810384912"
              className="w-full rounded-lg border border-outline bg-surface px-3 py-2 text-[13.5px]"
            />
          </div>
          <button
            type="submit"
            disabled={submitting || !utrInput.trim()}
            className="w-full py-2.5 rounded-lg bg-primary text-on-primary text-[13.5px] font-bold"
          >
            {submitting ? '...' : lang === 'mr' ? 'पेमेंट तपशील पाठवा' : 'Submit UPI Reference'}
          </button>
        </form>
      )}

      <div className="flex flex-col gap-2.5">
        {filtered.map((t) => {
          const total = Number(t.house_tax) + Number(t.water_tax);
          const badgeStyle =
            t.status === 'Paid'
              ? 'bg-emerald-100 text-emerald-800'
              : t.status === 'Verification Pending'
                ? 'bg-amber-100 text-amber-800'
                : 'bg-tile-rose text-error';
          return (
            <div key={t.id} className="bg-surface-container border border-outline rounded-xl p-3.5 space-y-2 shadow-sm">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[12px] font-metric font-bold text-primary">
                    {t.property_no} • {lang === 'mr' ? `वॉर्ड ${t.ward}` : `Ward ${t.ward}`} • FY {t.financial_year}
                  </div>
                  <div className="text-[15px] font-bold text-on-surface">{t.owner_name}</div>
                </div>
                <span className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${badgeStyle}`}>{t.status}</span>
              </div>

              <div className="grid grid-cols-3 gap-2 text-[12px] bg-surface rounded-lg p-2 border border-outline-variant">
                <div>
                  <div className="text-muted text-[10.5px]">{lang === 'mr' ? 'घरपट्टी' : 'House Tax'}</div>
                  <div className="font-bold">₹{t.house_tax}</div>
                </div>
                <div>
                  <div className="text-muted text-[10.5px]">{lang === 'mr' ? 'पाणीपट्टी' : 'Water Tax'}</div>
                  <div className="font-bold">₹{t.water_tax}</div>
                </div>
                <div>
                  <div className="text-muted text-[10.5px]">{lang === 'mr' ? 'एकूण देय' : 'Total Due'}</div>
                  <div className="font-bold text-primary">₹{total}</div>
                </div>
              </div>

              {t.status === 'Unpaid' && (
                <button
                  type="button"
                  onClick={() => {
                    setActiveTax(t);
                    setUtrInput('');
                  }}
                  className="w-full py-2 rounded-lg bg-primary text-on-primary text-[13px] font-bold inline-flex items-center justify-center gap-1.5"
                >
                  <span className="material-symbols-outlined text-[17px]">payments</span>
                  {lang === 'mr' ? `UPI द्वारे ₹${total} भरा` : `Pay ₹${total} via UPI`}
                </button>
              )}

              {t.status === 'Verification Pending' && (
                <div className="flex items-center gap-1.5 text-[12px] text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">
                  <span className="material-symbols-outlined text-[16px]">hourglass_top</span>
                  <span>{lang === 'mr' ? 'पडताळणी प्रलंबित' : 'Verification Pending'} • UTR: <b>{t.utr_ref}</b></span>
                </div>
              )}

              {t.status === 'Paid' && (
                <div className="flex flex-wrap items-center gap-2 pt-0.5">
                  {t.receipt_pdf_data_url && (
                    <a
                      href={t.receipt_pdf_data_url}
                      download={`${t.receipt_no || t.property_no}.pdf`}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-primary text-on-primary text-[12px] font-bold"
                    >
                      <span className="material-symbols-outlined text-[16px]">download</span>
                      {lang === 'mr' ? 'पावती PDF डाउनलोड' : 'Download Receipt PDF'}
                    </a>
                  )}
                  <button
                    type="button"
                    onClick={() => onVerifyReceipt(t.receipt_no || t.property_no)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-outline bg-surface text-[12px] font-semibold text-primary"
                  >
                    <span className="material-symbols-outlined text-[16px]">verified_user</span>
                    {lang === 'mr' ? 'पावती तपासा' : 'Verify Receipt'} ({t.receipt_no || t.property_no})
                  </button>
                </div>
              )}
            </div>
          );
        })}
        {filtered.length === 0 && (
          <div className="bg-surface-container border border-outline rounded-lg p-5 text-center text-[13px] text-muted">
            {lang === 'mr' ? 'कोणतीही मिळकत नोंद आढळली नाही.' : 'No matching property tax records found.'}
          </div>
        )}
      </div>
    </div>
  );
};
