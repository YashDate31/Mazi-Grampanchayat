import React, { useEffect, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import {
  checkCitizenApprovalStatus,
  loginCitizenAccount,
  registerCitizenAccount,
  saveCitizenProfile,
} from '../services/dataService';
import type { CitizenAccount } from '../types/database';

interface AuthPageProps {
  villageName: string;
  onAuthenticated: (user: CitizenAccount) => void;
}

async function compressPhoto(file: File): Promise<string> {
  return new Promise((resolve) => {
    const reader = new FileReader();
    reader.onload = () => {
      const img = new Image();
      img.onload = () => {
        const maxSide = 480;
        const scale = Math.min(1, maxSide / Math.max(img.width, img.height));
        const canvas = document.createElement('canvas');
        canvas.width = Math.round(img.width * scale);
        canvas.height = Math.round(img.height * scale);
        const ctx = canvas.getContext('2d');
        if (!ctx) {
          resolve(typeof reader.result === 'string' ? reader.result : '');
          return;
        }
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        resolve(canvas.toDataURL('image/jpeg', 0.8));
      };
      img.onerror = () => resolve(typeof reader.result === 'string' ? reader.result : '');
      img.src = typeof reader.result === 'string' ? reader.result : '';
    };
    reader.onerror = () => resolve('');
    reader.readAsDataURL(file);
  });
}

export const AuthPage: React.FC<AuthPageProps> = ({ villageName, onAuthenticated }) => {
  const { lang, setLang, t } = useLanguage();
  const [mode, setMode] = useState<'login' | 'register'>('login');

  // Login fields
  const [identifier, setIdentifier] = useState('');
  const [loginPassword, setLoginPassword] = useState('');

  // Registration fields (Name, Password, Voter ID, Optional Photo + Ward/Phone)
  const [fullName, setFullName] = useState('');
  const [voterId, setVoterId] = useState('');
  const [regPassword, setRegPassword] = useState('');
  const [ward, setWard] = useState(1);
  const [phone, setPhone] = useState('');
  const [photoDataUrl, setPhotoDataUrl] = useState('');

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [pendingUser, setPendingUser] = useState<CitizenAccount | null>(null);

  const acceptAndEnter = (user: CitizenAccount) => {
    saveCitizenProfile({
      full_name: user.full_name,
      phone: user.phone || '+91 9876543210',
      ward: user.ward || 1,
      sms_alerts_enabled: true,
    });
    onAuthenticated(user);
  };

  // Live poll while waiting for Admin approval
  useEffect(() => {
    if (!pendingUser || pendingUser.approval_status !== 'Pending') return;
    const timer = window.setInterval(async () => {
      const latest = await checkCitizenApprovalStatus(pendingUser.voter_id);
      if (!latest) return;
      if (latest.status === 'Approved') {
        acceptAndEnter(latest.user);
      } else if (latest.status === 'Rejected') {
        setPendingUser(latest.user);
      }
    }, 2500);
    return () => window.clearInterval(timer);
  });

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!identifier.trim() || !loginPassword) {
      setError(lang === 'mr' ? 'कृपया मतदार ओळखपत्र व पासवर्ड टाका.' : 'Please enter Voter ID / Name and password.');
      return;
    }
    setBusy(true);
    try {
      const res = await loginCitizenAccount(identifier, loginPassword);
      if (res.status === 'Approved') {
        acceptAndEnter(res.user);
      } else {
        setPendingUser(res.user);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Login failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    if (!fullName.trim() || !voterId.trim() || !regPassword) {
      setError(
        lang === 'mr'
          ? 'नाव, मतदार ओळखपत्र (Voter ID) आणि पासवर्ड आवश्यक आहे.'
          : 'Name, Voter ID, and password are required.'
      );
      return;
    }
    setBusy(true);
    try {
      const res = await registerCitizenAccount({
        full_name: fullName,
        voter_id: voterId,
        password: regPassword,
        ward,
        phone,
        photo_data_url: photoDataUrl,
      });
      setPendingUser(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Registration failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-surface flex justify-center">
      <div className="min-h-screen w-full max-w-[430px] bg-surface flex flex-col shadow-sm">
        {/* Header */}
        <header className="bg-primary-container border-b border-outline px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-10 h-10 rounded-lg bg-primary text-on-primary flex items-center justify-center">
              <span className="material-symbols-outlined text-[22px]">account_balance</span>
            </div>
            <div>
              <div className="text-[16px] font-bold text-on-surface leading-tight">{t('brandTitle')}</div>
              <div className="text-[12px] text-on-surface-variant">{villageName}</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setLang(lang === 'mr' ? 'en' : 'mr')}
            aria-label="भाषा बदला / Switch Language"
            className="inline-flex items-center gap-1 min-h-8 px-2.5 rounded-full bg-surface-container border border-outline text-[12px] font-bold text-primary"
          >
            {lang === 'mr' ? 'मराठी | EN' : 'EN | मराठी'}
          </button>
        </header>

        <div className="p-4 flex-1 flex flex-col gap-4">
          {pendingUser ? (
            <div className="bg-surface-container border border-outline rounded-xl p-5 space-y-3 text-center mt-4">
              <div
                className={`w-14 h-14 mx-auto rounded-full flex items-center justify-center text-[28px] ${
                  pendingUser.approval_status === 'Rejected' ? 'bg-tile-rose text-error' : 'bg-warning-container text-warning'
                }`}
              >
                <span className="material-symbols-outlined text-[30px]">
                  {pendingUser.approval_status === 'Rejected' ? 'cancel' : 'hourglass_top'}
                </span>
              </div>
              <h2 className="text-[18px] font-bold text-on-surface">
                {pendingUser.approval_status === 'Rejected' ? t('rejectedTitle') : t('pendingApprovalTitle')}
              </h2>
              <p className="text-[13px] text-on-surface-variant leading-relaxed">
                {pendingUser.approval_status === 'Rejected'
                  ? pendingUser.rejection_reason ||
                    (lang === 'mr' ? 'माहिती जुळली नाही. ग्रामपंचायत कार्यालयात संपर्क साधा.' : 'Details did not match records.')
                  : t('pendingApprovalDesc')}
              </p>
              <div className="bg-surface rounded-lg border border-outline-variant p-3 text-left text-[12.5px] space-y-1">
                <div><b>{lang === 'mr' ? 'नाव:' : 'Name:'}</b> {pendingUser.full_name}</div>
                <div><b>Voter ID:</b> <span className="font-metric">{pendingUser.voter_id}</span></div>
                <div><b>{lang === 'mr' ? 'वॉर्ड:' : 'Ward:'}</b> {pendingUser.ward}</div>
              </div>
              <div className="flex gap-2 pt-1">
                <button
                  type="button"
                  onClick={async () => {
                    const latest = await checkCitizenApprovalStatus(pendingUser.voter_id);
                    if (latest?.status === 'Approved') {
                      acceptAndEnter(latest.user);
                    } else if (latest) {
                      setPendingUser(latest.user);
                    }
                  }}
                  className="flex-1 py-2.5 rounded-lg bg-primary text-on-primary text-[13px] font-bold"
                >
                  {lang === 'mr' ? 'स्थिती तपासा' : 'Check Approval'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setPendingUser(null);
                    setMode('login');
                  }}
                  className="flex-1 py-2.5 rounded-lg border border-outline bg-surface text-[13px] font-semibold"
                >
                  {t('back')}
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="space-y-1 pt-1">
                <h1 className="text-[22px] font-bold text-on-surface">{t('greeting')}</h1>
                <p className="text-[13px] text-on-surface-variant">{t('authSubtitle')}</p>
              </div>

              {/* Tabs */}
              <div className="grid grid-cols-2 gap-1 p-1 rounded-xl bg-surface-container border border-outline">
                <button
                  type="button"
                  onClick={() => {
                    setError('');
                    setMode('login');
                  }}
                  className={`py-2 rounded-lg text-[13.5px] font-bold transition-colors ${
                    mode === 'login' ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
                  }`}
                >
                  {t('loginTab')}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setError('');
                    setMode('register');
                  }}
                  className={`py-2 rounded-lg text-[13.5px] font-bold transition-colors ${
                    mode === 'register' ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
                  }`}
                >
                  {t('registerTab')}
                </button>
              </div>

              {mode === 'login' ? (
                <form onSubmit={(e) => void handleLogin(e)} className="bg-surface-container border border-outline rounded-xl p-4 space-y-3">
                  <div>
                    <label className="block text-[12px] font-semibold text-on-surface mb-1">{t('identifierLabel')}</label>
                    <input
                      type="text"
                      value={identifier}
                      onChange={(e) => setIdentifier(e.target.value)}
                      placeholder="MH20260001"
                      className="w-full rounded-lg border-outline text-[14px]"
                    />
                  </div>
                  <div>
                    <label className="block text-[12px] font-semibold text-on-surface mb-1">{t('passwordLabel')}</label>
                    <input
                      type="password"
                      value={loginPassword}
                      onChange={(e) => setLoginPassword(e.target.value)}
                      placeholder="••••"
                      className="w-full rounded-lg border-outline text-[14px]"
                    />
                  </div>

                  {error && (
                    <div className="text-[12.5px] text-error font-semibold space-y-1">
                      <div>{error}</div>
                      {error.toLowerCase().includes('register') && (
                        <button
                          type="button"
                          onClick={() => {
                            setVoterId(identifier.toUpperCase());
                            setError('');
                            setMode('register');
                          }}
                          className="text-primary underline text-[12px]"
                        >
                          {lang === 'mr' ? 'येथे नवीन नोंदणी करा →' : 'Register as a new citizen →'}
                        </button>
                      )}
                    </div>
                  )}

                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full py-2.5 rounded-lg bg-primary text-on-primary text-[14px] font-bold disabled:opacity-50"
                  >
                    {busy ? '...' : t('loginBtn')}
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setIdentifier('MH20260001');
                      setLoginPassword('1234');
                    }}
                    className="w-full py-2 rounded-lg bg-primary-container/70 text-primary text-[12px] font-semibold"
                  >
                    {lang === 'mr'
                      ? 'डेमो नागरिक भरा: Voter ID MH20260001 • पासवर्ड 1234'
                      : 'Fill Demo Citizen: Voter ID MH20260001 • Password 1234'}
                  </button>
                </form>
              ) : (
                <form onSubmit={(e) => void handleRegister(e)} className="bg-surface-container border border-outline rounded-xl p-4 space-y-3">
                  <div>
                    <label className="block text-[12px] font-semibold text-on-surface mb-1">{t('fullNameLabel')}</label>
                    <input
                      type="text"
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder={lang === 'mr' ? 'उदा. रमेश पाटील' : 'e.g. Ramesh Patil'}
                      className="w-full rounded-lg border-outline text-[14px]"
                    />
                  </div>
                  <div>
                    <label className="block text-[12px] font-semibold text-on-surface mb-1">{t('voterIdLabel')}</label>
                    <input
                      type="text"
                      value={voterId}
                      onChange={(e) => setVoterId(e.target.value)}
                      placeholder="e.g. MH12345678"
                      className="w-full rounded-lg border-outline text-[14px] uppercase"
                    />
                  </div>
                  <div>
                    <label className="block text-[12px] font-semibold text-on-surface mb-1">{t('passwordLabel')} *</label>
                    <input
                      type="password"
                      value={regPassword}
                      onChange={(e) => setRegPassword(e.target.value)}
                      placeholder="••••"
                      className="w-full rounded-lg border-outline text-[14px]"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block text-[12px] font-semibold text-on-surface mb-1">
                        {lang === 'mr' ? 'वॉर्ड' : 'Ward'}
                      </label>
                      <select
                        value={ward}
                        onChange={(e) => setWard(Number(e.target.value))}
                        className="w-full rounded-lg border-outline text-[13.5px]"
                      >
                        {[1, 2, 3, 4, 5, 6].map((w) => (
                          <option key={w} value={w}>
                            {lang === 'mr' ? `वॉर्ड ${w}` : `Ward ${w}`}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div>
                      <label className="block text-[12px] font-semibold text-on-surface mb-1">
                        {lang === 'mr' ? 'मोबाईल (ऐच्छिक)' : 'Phone (Optional)'}
                      </label>
                      <input
                        type="tel"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="+91 98..."
                        className="w-full rounded-lg border-outline text-[13.5px]"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-[12px] font-semibold text-on-surface mb-1">
                      {t('photoOptionalLabel')}
                    </label>
                    <input
                      type="file"
                      accept="image/*"
                      onChange={async (e) => {
                        const f = e.target.files?.[0];
                        if (!f) return;
                        const dataUrl = await compressPhoto(f);
                        setPhotoDataUrl(dataUrl);
                      }}
                      className="block w-full text-[12px] text-on-surface-variant"
                    />
                    {photoDataUrl && (
                      <div className="mt-2 flex items-center gap-2">
                        <img src={photoDataUrl} alt="Preview" className="w-14 h-14 rounded-lg object-cover border border-outline" />
                        <button
                          type="button"
                          onClick={() => setPhotoDataUrl('')}
                          className="text-[11.5px] text-error font-semibold"
                        >
                          {lang === 'mr' ? 'फोटो काढा' : 'Remove photo'}
                        </button>
                      </div>
                    )}
                  </div>

                  {error && <div className="text-[12.5px] text-error font-semibold">{error}</div>}

                  <button
                    type="submit"
                    disabled={busy}
                    className="w-full py-2.5 rounded-lg bg-primary text-on-primary text-[14px] font-bold disabled:opacity-50"
                  >
                    {busy ? '...' : t('registerBtn')}
                  </button>
                </form>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
};
