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
  talukaDistrict?: string;
  helplinePhone?: string;
  stats?: {
    schemesCount: number;
    worksCount: number;
    noticesCount: number;
    emergencyCount: number;
  };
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

export const AuthPage: React.FC<AuthPageProps> = ({
  villageName,
  talukaDistrict,
  helplinePhone = '+91 2133 224100',
  stats = { schemesCount: 6, worksCount: 6, noticesCount: 4, emergencyCount: 5 },
  onAuthenticated,
}) => {
  const { lang, setLang, t } = useLanguage();
  const [mode, setMode] = useState<'login' | 'register'>('login');

  // Login fields
  const [identifier, setIdentifier] = useState('');
  const [loginPassword, setLoginPassword] = useState('');
  const [showPass, setShowPass] = useState(false);
  const [guestWard, setGuestWard] = useState(1);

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
      phone: user.phone || (user.voter_id === 'GUEST' ? 'Guest' : '+91 9876543210'),
      ward: user.ward || 1,
      sms_alerts_enabled: user.voter_id !== 'GUEST',
    });
    onAuthenticated(user);
  };

  const enterAsGuest = () => {
    const guestUser: CitizenAccount = {
      id: 'guest-user',
      full_name: lang === 'mr' ? 'अतिथी ग्रामस्थ (Guest)' : 'Guest Villager',
      voter_id: 'GUEST',
      phone: '',
      ward: guestWard,
      photo_data_url: '',
      approval_status: 'Approved',
      rejection_reason: '',
    };
    acceptAndEnter(guestUser);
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

  const featureHighlights =
    lang === 'mr'
      ? [
          { icon: 'description', title: 'डिजिटल दाखले', sub: 'जन्म, रहिवासी, ८अ घरपट्टी', bg: 'bg-emerald-50 text-emerald-800' },
          { icon: 'smart_toy', title: 'ग्राम मित्र AI', sub: '२४x७ मराठी सहाय्यक (Groq)', bg: 'bg-sky-50 text-sky-800' },
          { icon: 'construction', title: 'कामे व निधी', sub: 'पारदर्शक गाव विकास', bg: 'bg-amber-50 text-amber-800' },
          { icon: 'emergency', title: 'तातडीची मदत', sub: 'रुग्णालय, पोलीस, १०८', bg: 'bg-rose-50 text-rose-800' },
        ]
      : [
          { icon: 'description', title: 'Digital Certificates', sub: 'Birth, Residence & 8A Tax', bg: 'bg-emerald-50 text-emerald-800' },
          { icon: 'smart_toy', title: 'Gram Mitra AI', sub: '24x7 Smart Helpdesk (Groq)', bg: 'bg-sky-50 text-sky-800' },
          { icon: 'construction', title: 'Funds & Works', sub: 'Live village budget & progress', bg: 'bg-amber-50 text-amber-800' },
          { icon: 'emergency', title: '24x7 Emergency', sub: 'Doctors, Police & Ambulance', bg: 'bg-rose-50 text-rose-800' },
        ];

  return (
    <div className="min-h-screen bg-surface flex justify-center">
      <div className="min-h-screen w-full max-w-[430px] bg-surface flex flex-col shadow-sm">
        {/* Top Civic Hero Banner */}
        <header
          style={{ background: 'linear-gradient(135deg, #065F46 0%, #0F766E 65%, #115E59 100%)' }}
          className="text-white px-4 pt-4 pb-5 shadow-sm"
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <div className="w-11 h-11 rounded-xl bg-white/15 border border-white/25 text-amber-300 flex items-center justify-center shrink-0">
                <span className="material-symbols-outlined text-[24px]">account_balance</span>
              </div>
              <div>
                <div className="text-[17px] font-bold leading-tight">{t('brandTitle')}</div>
                <div className="text-[12px] text-emerald-100">
                  {villageName}
                  {talukaDistrict ? ` • ${talukaDistrict}` : ''}
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setLang(lang === 'mr' ? 'en' : 'mr')}
              aria-label="भाषा बदला / Switch Language"
              className="inline-flex items-center gap-1 min-h-8 px-2.5 rounded-full bg-white text-emerald-900 text-[12px] font-bold shadow-xs"
            >
              {lang === 'mr' ? 'मराठी | EN' : 'EN | मराठी'}
            </button>
          </div>

          <div className="mt-3.5 bg-white/10 border border-white/15 rounded-xl p-3 space-y-2">
            <div className="text-[13px] font-semibold text-white">
              {lang === 'mr'
                ? 'आपल्या गावाची डिजिटल ग्रामपंचायत — पारदर्शक, वेगवान आणि २४ तास सेवा.'
                : 'Digital Citizen Portal — Fast certificates, grievances, live works & 24x7 AI support.'}
            </div>
            <div className="grid grid-cols-3 gap-1.5 text-center">
              <div className="bg-black/15 rounded-lg py-1.5 px-1">
                <div className="text-[14px] font-metric font-bold text-amber-300">{stats.schemesCount}+</div>
                <div className="text-[10.5px] text-emerald-100">{lang === 'mr' ? 'योजना' : 'Schemes'}</div>
              </div>
              <div className="bg-black/15 rounded-lg py-1.5 px-1">
                <div className="text-[14px] font-metric font-bold text-emerald-200">{stats.worksCount}</div>
                <div className="text-[10.5px] text-emerald-100">{lang === 'mr' ? 'विकासकामे' : 'Works'}</div>
              </div>
              <div className="bg-black/15 rounded-lg py-1.5 px-1">
                <div className="text-[14px] font-metric font-bold text-white">{stats.emergencyCount}+</div>
                <div className="text-[10.5px] text-emerald-100">{lang === 'mr' ? 'आपत्कालीन सेवा' : 'Emergency'}</div>
              </div>
            </div>
          </div>
        </header>

        <div className="p-4 flex-1 flex flex-col gap-3.5 -mt-2 bg-surface rounded-t-2xl">
          {pendingUser ? (
            <div className="bg-surface-container border border-outline rounded-xl p-5 space-y-3 text-center mt-2 shadow-xs">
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
              <div className="space-y-0.5 pt-1">
                <h1 className="text-[20px] font-bold text-on-surface">{t('greeting')}</h1>
                <p className="text-[12.5px] text-on-surface-variant">{t('authSubtitle')}</p>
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
                <form onSubmit={(e) => void handleLogin(e)} className="bg-surface-container border border-outline rounded-xl p-4 space-y-3 shadow-xs">
                  <div>
                    <label className="block text-[12px] font-semibold text-on-surface mb-1">{t('identifierLabel')}</label>
                    <div className="relative flex items-center">
                      <span className="material-symbols-outlined text-[18px] text-on-surface-variant absolute left-3 pointer-events-none">
                        badge
                      </span>
                      <input
                        type="text"
                        value={identifier}
                        onChange={(e) => setIdentifier(e.target.value)}
                        placeholder="MH20260001"
                        className="w-full rounded-lg border-outline pl-9 pr-3 py-2 text-[14px]"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-[12px] font-semibold text-on-surface mb-1">{t('passwordLabel')}</label>
                    <div className="relative flex items-center">
                      <span className="material-symbols-outlined text-[18px] text-on-surface-variant absolute left-3 pointer-events-none">
                        lock
                      </span>
                      <input
                        type={showPass ? 'text' : 'password'}
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        placeholder="••••"
                        className="w-full rounded-lg border-outline pl-9 pr-10 py-2 text-[14px]"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPass((v) => !v)}
                        aria-label="Toggle password"
                        className="absolute right-2.5 text-on-surface-variant"
                      >
                        <span className="material-symbols-outlined text-[18px]">
                          {showPass ? 'visibility_off' : 'visibility'}
                        </span>
                      </button>
                    </div>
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
                    className="w-full py-2.5 rounded-lg bg-primary text-on-primary text-[14px] font-bold disabled:opacity-50 shadow-xs"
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
                <form onSubmit={(e) => void handleRegister(e)} className="bg-surface-container border border-outline rounded-xl p-4 space-y-3 shadow-xs">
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

              {/* Continue as Guest (for Under-18 Citizens, Students & Visitors without Voter ID) */}
              <div className="bg-amber-50/80 border border-amber-200 rounded-xl p-3.5 space-y-2.5">
                <div className="flex items-start gap-2.5">
                  <div className="w-9 h-9 rounded-lg bg-amber-100 text-amber-800 flex items-center justify-center shrink-0">
                    <span className="material-symbols-outlined text-[20px]">person_play</span>
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="text-[13.5px] font-bold text-slate-900">
                      {lang === 'mr' ? 'मतदार ओळखपत्र नाही / १८ वर्षांखालील?' : 'No Voter ID / Under 18 Resident?'}
                    </div>
                    <div className="text-[11.5px] text-slate-600 leading-snug">
                      {lang === 'mr'
                        ? 'विद्यार्थी, नवीन रहिवासी व इतर ग्रामस्थ थेट अतिथी (Guest) म्हणून पोर्टल वापरू शकतात.'
                        : 'Students, under-18 youth & villagers without a Voter ID can browse notices, schemes, works & AI help immediately.'}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <select
                    aria-label="Guest Ward"
                    value={guestWard}
                    onChange={(e) => setGuestWard(Number(e.target.value))}
                    className="rounded-lg border-amber-300 bg-white text-[12.5px] py-2 px-2.5 font-semibold text-slate-700"
                  >
                    {[1, 2, 3, 4, 5, 6].map((w) => (
                      <option key={w} value={w}>
                        {lang === 'mr' ? `वॉर्ड ${w}` : `Ward ${w}`}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={enterAsGuest}
                    className="flex-1 py-2.5 px-3 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-[13.5px] font-bold flex items-center justify-center gap-1.5 shadow-xs"
                  >
                    <span>{lang === 'mr' ? 'अतिथी म्हणून पुढे जा' : 'Continue as Guest'}</span>
                    <span className="material-symbols-outlined text-[17px]">arrow_forward</span>
                  </button>
                </div>
              </div>

              {/* Portal Services Highlights */}
              <div className="space-y-2 pt-1">
                <div className="text-[12px] font-bold uppercase tracking-wide text-on-surface-variant">
                  {lang === 'mr' ? 'पोर्टलवरील प्रमुख डिजिटल सेवा' : 'Services Inside Your Gram Portal'}
                </div>
                <div className="grid grid-cols-2 gap-2">
                  {featureHighlights.map((item) => (
                    <div
                      key={item.title}
                      className="bg-surface-container border border-outline rounded-xl p-2.5 flex items-start gap-2"
                    >
                      <span className={`w-8 h-8 rounded-lg ${item.bg} flex items-center justify-center shrink-0`}>
                        <span className="material-symbols-outlined text-[18px]">{item.icon}</span>
                      </span>
                      <div className="min-w-0">
                        <div className="text-[12.5px] font-bold text-on-surface leading-tight">{item.title}</div>
                        <div className="text-[11px] text-on-surface-variant leading-tight mt-0.5">{item.sub}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Quick Emergency & Helpline Footer */}
              <div className="mt-auto bg-surface-container border border-outline rounded-xl p-3 flex items-center justify-between gap-2 text-[11.5px]">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="material-symbols-outlined text-primary text-[18px]">support_agent</span>
                  <div className="truncate">
                    <span className="font-semibold text-on-surface">
                      {lang === 'mr' ? 'ग्रामपंचायत हेल्पलाईन:' : 'Helpline:'}
                    </span>{' '}
                    <span className="font-metric text-primary font-bold">{helplinePhone}</span>
                  </div>
                </div>
                <a
                  href="tel:108"
                  className="px-2.5 py-1 rounded-full bg-rose-50 text-rose-700 border border-rose-200 font-bold whitespace-nowrap"
                >
                  🚑 108 SOS
                </a>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
