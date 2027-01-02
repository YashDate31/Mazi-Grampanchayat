import React, { useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { getCitizenProfile, saveCitizenProfile } from '../services/dataService';
import type {
  CertificateApplication,
  CitizenAccount,
  CitizenProfile,
  DocumentSignRequest,
  TaxAssessment,
} from '../types/database';

interface ProfilePageProps {
  myComplaintsCount: number;
  myCertificatesCount: number;
  certificates?: CertificateApplication[];
  signRequests?: DocumentSignRequest[];
  taxAssessments?: TaxAssessment[];
  connectionMode: 'supabase' | 'local_bridge' | 'offline_memory';
  loggedInUser?: CitizenAccount | null;
  onLogout?: () => void;
  onVerifyToken?: (token: string) => void;
}

export const ProfilePage: React.FC<ProfilePageProps> = ({
  myComplaintsCount,
  myCertificatesCount,
  certificates = [],
  signRequests = [],
  taxAssessments = [],
  connectionMode,
  loggedInUser,
  onLogout,
  onVerifyToken,
}) => {
  const { lang, setLang, t } = useLanguage();
  const [profile, setProfile] = useState<CitizenProfile>(() => getCitizenProfile());
  const [savedToast, setSavedToast] = useState(false);

  const update = (patch: Partial<CitizenProfile>) => {
    const next = { ...profile, ...patch };
    setProfile(next);
    saveCitizenProfile(next);
    setSavedToast(true);
    setTimeout(() => setSavedToast(false), 2000);
  };

  const syncLabel =
    connectionMode === 'supabase'
      ? 'Supabase Live'
      : connectionMode === 'local_bridge'
      ? lang === 'mr'
        ? 'ग्रामपंचायत सर्व्हरशी थेट जोडलेले ✓'
        : 'Live Connected to Admin Software ✓'
      : lang === 'mr'
      ? 'स्टँडअलोन डेमो मोड'
      : 'Standalone Demo Mode';

  return (
    <div className="p-4 flex flex-col gap-3">
      <h1 className="text-[20px] font-bold text-on-surface">{t('profileTitle')}</h1>

      <div className="bg-surface-container border border-outline rounded-lg p-4 flex items-center gap-3.5">
        {loggedInUser?.photo_data_url ? (
          <img
            src={loggedInUser.photo_data_url}
            alt={profile.full_name}
            className="w-14 h-14 rounded-full object-cover border border-primary shrink-0"
          />
        ) : (
          <div className="w-14 h-14 rounded-full bg-primary text-on-primary flex items-center justify-center text-[22px] font-bold shrink-0">
            {profile.full_name.slice(0, 1)}
          </div>
        )}
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <div className="text-[16px] font-bold text-on-surface truncate">{profile.full_name}</div>
            {loggedInUser?.voter_id === 'GUEST' && (
              <span className="px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 text-[10.5px] font-bold">
                {lang === 'mr' ? 'अतिथी प्रवेश (Guest)' : 'Guest Access'}
              </span>
            )}
          </div>
          <div className="text-[12.5px] font-metric text-on-surface-variant">
            {loggedInUser?.voter_id && loggedInUser.voter_id !== 'GUEST' ? `Voter ID: ${loggedInUser.voter_id} • ` : ''}
            {profile.phone}
          </div>
          <div className="text-[12px] text-primary font-semibold mt-0.5">
            {lang === 'mr'
              ? `अवसरी खुर्द, वॉर्ड ${profile.ward}, ता. आंबेगाव`
              : `Awasari Khurd, Ward ${profile.ward}, Tal. Ambegaon`}
          </div>
        </div>
      </div>

      {loggedInUser?.voter_id === 'GUEST' && onLogout && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 flex items-center justify-between gap-2">
          <div className="text-[12px] text-amber-900">
            {lang === 'mr'
              ? 'तुम्ही अतिथी मोडमध्ये आहात. वैयक्तिक मतदार खात्यासाठी लॉगिन किंवा नोंदणी करा.'
              : 'You are browsing in Guest Mode. Sign in or register for voter verification.'}
          </div>
          <button
            type="button"
            onClick={onLogout}
            className="px-3 py-1.5 rounded-md bg-amber-600 text-white text-[12px] font-bold whitespace-nowrap"
          >
            {lang === 'mr' ? 'लॉगिन / नोंदणी' : 'Login / Register'}
          </button>
        </div>
      )}

      <div className="grid grid-cols-2 gap-3">
        <div className="bg-surface-container border border-outline rounded-lg p-3 text-center">
          <div className="text-[20px] font-metric font-bold text-primary">{myComplaintsCount}</div>
          <div className="text-[12px] text-on-surface-variant">{t('myComplaints')}</div>
        </div>
        <div className="bg-surface-container border border-outline rounded-lg p-3 text-center">
          <div className="text-[20px] font-metric font-bold text-info">{myCertificatesCount}</div>
          <div className="text-[12px] text-on-surface-variant">{t('myCertificates')}</div>
        </div>
      </div>

      <div className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2.5">
        <div className="text-[13px] font-bold text-on-surface">
          {lang === 'mr' ? 'नागरिक माहिती (अद्ययावत करा)' : 'Citizen Details'}
        </div>
        <input
          type="text"
          value={profile.full_name}
          onChange={(e) => update({ full_name: e.target.value })}
          className="w-full rounded-md border-outline text-[13.5px]"
        />
        <div className="grid grid-cols-2 gap-2">
          <input
            type="tel"
            value={profile.phone}
            onChange={(e) => update({ phone: e.target.value })}
            className="rounded-md border-outline text-[13.5px]"
          />
          <select
            value={profile.ward}
            onChange={(e) => update({ ward: Number(e.target.value) })}
            className="rounded-md border-outline text-[13.5px]"
          >
            {[1, 2, 3, 4, 5, 6].map((w) => (
              <option key={w} value={w}>
                {lang === 'mr' ? `वॉर्ड ${w}` : `Ward ${w}`}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="bg-surface-container border border-outline rounded-lg divide-y divide-outline">
        <div className="p-3.5 flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="material-symbols-outlined text-primary text-[20px]">translate</span>
            <span className="text-[14px] font-semibold">{t('langSwitchLabel')}</span>
          </div>
          <div className="inline-flex rounded-full border border-outline overflow-hidden">
            <button
              type="button"
              onClick={() => setLang('mr')}
              className={`px-3 py-1 text-[12px] font-semibold ${
                lang === 'mr' ? 'bg-primary text-on-primary' : 'bg-surface text-on-surface-variant'
              }`}
            >
              मराठी
            </button>
            <button
              type="button"
              onClick={() => setLang('en')}
              className={`px-3 py-1 text-[12px] font-semibold ${
                lang === 'en' ? 'bg-primary text-on-primary' : 'bg-surface text-on-surface-variant'
              }`}
            >
              English
            </button>
          </div>
        </div>

        <label className="p-3.5 flex items-center justify-between gap-2 cursor-pointer">
          <div className="flex items-center gap-2">
            <span className="material-symbols-outlined text-primary text-[20px]">sms</span>
            <span className="text-[14px] font-semibold">{t('smsToggleLabel')}</span>
          </div>
          <input
            type="checkbox"
            checked={profile.sms_alerts_enabled}
            onChange={(e) => update({ sms_alerts_enabled: e.target.checked })}
            className="rounded text-primary focus:ring-primary"
          />
        </label>

        <div className="p-3.5 flex items-center justify-between gap-2 text-[13px]">
          <span className="text-on-surface-variant font-medium">{t('syncModeLabel')}</span>
          <span className={`font-semibold ${connectionMode === 'offline_memory' ? 'text-warning' : 'text-success'}`}>
            {syncLabel}
          </span>
        </div>
      </div>

      {savedToast && (
        <div className="text-center text-[12px] font-semibold text-success">
          {lang === 'mr' ? 'बदल जतन केले ✓' : 'Saved ✓'}
        </div>
      )}

      {/* Citizen Digital Document Locker */}
      {(() => {
        const myPhone = profile.phone.replace(/\D/g, '').slice(-10);
        const myName = profile.full_name.trim().toLowerCase();
        const isGuest = loggedInUser?.voter_id === 'GUEST';
        const owns = (phone?: string, name?: string) => {
          if (isGuest) return false;
          if (myPhone.length >= 10 && (phone || '').replace(/\D/g, '').endsWith(myPhone)) return true;
          if (myName && (name || '').trim().toLowerCase() === myName) return true;
          return false;
        };
        const myCerts = certificates.filter((c) => c.status === 'Approved' && owns(c.applicant_phone, c.applicant_name));
        const mySigned = signRequests.filter((s) => s.status === 'Signed' && owns(s.citizen_phone, s.citizen_name));
        const myTaxes = taxAssessments.filter((tx) => tx.status === 'Paid' && owns(tx.owner_phone, tx.owner_name));
        const totalDocs = myCerts.length + mySigned.length + myTaxes.length;

        return (
          <div className="bg-surface-container border border-outline rounded-lg p-3.5 space-y-2.5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-[13.5px] font-bold text-on-surface">
                <span className="material-symbols-outlined text-primary text-[19px]">folder_shared</span>
                {lang === 'mr' ? 'माझे डिजिटल दस्तऐवज लॉकर' : 'My Digital Documents Locker'}
              </div>
              <span className="text-[11px] font-semibold text-primary">
                {totalDocs} {lang === 'mr' ? 'दस्तऐवज' : 'Docs'}
              </span>
            </div>

            {totalDocs === 0 ? (
              <div className="text-[12px] text-muted bg-surface border border-outline-variant rounded-lg p-3 text-center">
                {isGuest
                  ? lang === 'mr'
                    ? 'तुमचे अधिकृत दाखले पाहण्यासाठी लॉगिन करा.'
                    : 'Sign in with your verified account to access your issued documents.'
                  : lang === 'mr'
                    ? 'अद्याप कोणतेही जारी केलेले दस्तऐवज नाहीत.'
                    : 'No issued certificates, signed documents, or tax receipts yet.'}
              </div>
            ) : (
              <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1">
                {myCerts.map((c) => (
                  <div key={c.id} className="rounded-lg bg-surface border border-outline-variant p-2.5 flex items-center justify-between gap-2 text-[12px]">
                    <div className="min-w-0">
                      <div className="font-bold text-on-surface truncate">{c.certificate_type}</div>
                      <div className="text-[11px] text-muted">{c.application_no} • {c.applicant_name}</div>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      {c.issued_pdf_data_url && (
                        <a
                          href={c.issued_pdf_data_url}
                          download={`${c.application_no}.pdf`}
                          className="px-2 py-1 rounded bg-primary text-on-primary text-[11px] font-bold"
                        >
                          PDF
                        </a>
                      )}
                      {onVerifyToken && (
                        <button
                          type="button"
                          onClick={() => onVerifyToken(c.issued_qr_token || c.application_no)}
                          className="px-2 py-1 rounded border border-outline text-primary text-[11px] font-semibold"
                        >
                          QR
                        </button>
                      )}
                    </div>
                  </div>
                ))}

                {mySigned.map((s) => {
                  const isImg = s.signed_doc_data_url?.startsWith('data:image/');
                  return (
                    <div key={s.id} className="rounded-lg bg-surface border border-outline-variant p-2.5 flex items-center justify-between gap-2 text-[12px]">
                      <div className="min-w-0">
                        <div className="font-bold text-on-surface truncate">{s.document_title}</div>
                        <div className="text-[11px] text-muted">{s.request_no} • E-Signed</div>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0">
                        {s.signed_doc_data_url && (
                          <a
                            href={s.signed_doc_data_url}
                            download={isImg ? `${s.request_no}-signed.png` : `${s.request_no}-signed.pdf`}
                            className="px-2 py-1 rounded bg-primary text-on-primary text-[11px] font-bold"
                          >
                            {isImg ? 'IMG' : 'PDF'}
                          </a>
                        )}
                        {onVerifyToken && (
                          <button
                            type="button"
                            onClick={() => onVerifyToken(s.signature_hash || s.request_no)}
                            className="px-2 py-1 rounded border border-outline text-primary text-[11px] font-semibold"
                          >
                            QR
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })}

                {myTaxes.map((tx) => (
                  <div key={tx.id} className="rounded-lg bg-surface border border-outline-variant p-2.5 flex items-center justify-between gap-2 text-[12px]">
                    <div className="min-w-0">
                      <div className="font-bold text-on-surface truncate">Tax Receipt • {tx.property_no}</div>
                      <div className="text-[11px] text-muted">{tx.receipt_no || tx.property_no} • ₹{tx.paid_amount || Number(tx.house_tax) + Number(tx.water_tax)}</div>
                    </div>
                    {tx.receipt_pdf_data_url && (
                      <a
                        href={tx.receipt_pdf_data_url}
                        download={`${tx.receipt_no || tx.property_no}.pdf`}
                        className="px-2 py-1 rounded bg-primary text-on-primary text-[11px] font-bold shrink-0"
                      >
                        PDF
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })()}

      {onLogout && (
        <button
          type="button"
          onClick={onLogout}
          className="w-full py-2.5 rounded-lg bg-tile-rose text-error border border-error/30 text-[13.5px] font-bold"
        >
          {t('logoutBtn')}
        </button>
      )}
    </div>
  );
};
