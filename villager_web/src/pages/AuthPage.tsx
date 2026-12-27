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
  helplinePhone = '+91 2133 224100',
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

  return (
    <div
      className="min-h-screen flex justify-center sm:items-center sm:py-6"
      style={{
        backgroundColor: '#F3F7F5',
        backgroundImage:
          'radial-gradient(at 15% 10%, rgba(16, 185, 129, 0.16) 0px, transparent 50%), radial-gradient(at 85% 90%, rgba(245, 158, 11, 0.12) 0px, transparent 48%), radial-gradient(rgba(6, 78, 59, 0.05) 1px, transparent 1px)',
        backgroundSize: '100% 100%, 100% 100%, 20px 20px',
      }}
    >
      <div className="min-h-screen sm:min-h-[690px] w-full max-w-[430px] bg-[#F8FAF9] flex flex-col justify-between sm:rounded-[32px] sm:shadow-[0_24px_60px_-15px_rgba(6,78,59,0.28)] sm:border sm:border-emerald-950/10 overflow-hidden">
        {/* Civic Header with Tricolor Bar + Illustrated Village Horizon */}
        <header
          style={{ background: 'linear-gradient(145deg, #022C22 0%, #065F46 58%, #0D9488 100%)' }}
          className="relative overflow-hidden text-white px-5 pt-0 pb-14 rounded-b-[34px] shadow-md"
        >
          {/* Top Tricolor Accent */}
          <div
            className="h-1 -mx-5 mb-5"
            style={{ background: 'linear-gradient(90deg, #F97316 0%, #FFFFFF 50%, #22C55E 100%)' }}
          />

          {/* Ambient Glow Orbs */}
          <div className="pointer-events-none absolute -top-8 -right-8 w-40 h-40 rounded-full bg-emerald-300/15 blur-xl" />
          <div className="pointer-events-none absolute top-10 -left-10 w-32 h-32 rounded-full bg-amber-300/15 blur-xl" />

          {/* Subtle SVG Village Horizon Silhouette */}
          <svg
            aria-hidden="true"
            viewBox="0 0 430 64"
            className="pointer-events-none absolute bottom-0 left-0 w-full h-14 text-white/[0.08]"
            preserveAspectRatio="none"
          >
            <path
              fill="currentColor"
              d="M0,64 L0,46 Q45,28 95,42 T195,38 T295,44 T430,34 L430,64 Z"
            />
            <circle cx="355" cy="18" r="10" fill="rgba(251, 191, 36, 0.22)" />
            <path
              fill="rgba(255,255,255,0.12)"
              d="M52,64 V44 L66,34 L80,44 V64 Z M118,64 V40 H150 V64 Z M134,30 L156,40 H112 Z M268,64 V45 L280,37 L292,45 V64 Z"
            />
          </svg>

          <div className="relative flex items-center justify-between gap-2">
            <div className="flex items-center gap-3 min-w-0">
              {/* Custom Panchayat Crest Badge */}
              <div className="w-12 h-12 rounded-2xl bg-white/15 border border-amber-300/45 flex items-center justify-center shrink-0 shadow-sm backdrop-blur-md">
                <svg viewBox="0 0 32 32" className="w-7 h-7" fill="none">
                  <path
                    d="M16 3L27 7.5V15.5C27 22.1 22.3 27.6 16 29.5C9.7 27.6 5 22.1 5 15.5V7.5L16 3Z"
                    fill="rgba(255,255,255,0.14)"
                    stroke="#FCD34D"
                    strokeWidth="1.6"
                  />
                  <path
                    d="M10.5 21H21.5M12 21V14.5M16 21V14.5M20 21V14.5M10 14.5L16 10.5L22 14.5H10Z"
                    stroke="#FFFFFF"
                    strokeWidth="1.6"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </div>
              <div className="min-w-0">
                <div className="text-[19px] font-bold tracking-tight text-white leading-tight truncate drop-shadow-xs">
                  {t('brandTitle')}
                </div>
                <div className="inline-flex items-center gap-1.5 mt-1 px-2 py-0.5 rounded-full bg-white/12 border border-white/15 text-[11px] font-medium text-emerald-50 truncate">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-300 animate-pulse inline-block" />
                  {villageName}
                </div>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setLang(lang === 'mr' ? 'en' : 'mr')}
              aria-label="भाषा बदला / Switch Language"
              className="inline-flex items-center gap-1 min-h-8 px-3 rounded-full bg-white/15 backdrop-blur-md border border-white/30 text-white text-[11.5px] font-bold shadow-xs shrink-0 hover:bg-white/25 transition-colors"
            >
              <span className="material-symbols-outlined text-[15px]">translate</span>
              {lang === 'mr' ? 'मराठी | EN' : 'EN | मराठी'}
            </button>
          </div>
        </header>

        <div className="flex-1 flex flex-col justify-start gap-3.5 px-4 pb-4 -mt-9 relative z-10">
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
              {/* Floating Glass Auth Container */}
              <div className="bg-white/95 backdrop-blur-md border border-emerald-950/10 rounded-[26px] p-4 shadow-[0_18px_42px_-14px_rgba(6,78,59,0.22)] space-y-3.5">
                <div className="text-center space-y-0.5 pt-0.5">
                  <h1 className="text-[20px] font-bold tracking-tight text-slate-900">{t('greeting')}</h1>
                  <p className="text-[12px] text-slate-500">{t('authSubtitle')}</p>
                </div>

                {/* Elevated Segmented Tabs */}
                <div className="grid grid-cols-2 gap-1 p-1 rounded-2xl bg-emerald-950/[0.05] border border-emerald-950/10">
                  <button
                    type="button"
                    onClick={() => {
                      setError('');
                      setMode('login');
                    }}
                    className={`py-2 rounded-xl text-[13.5px] font-bold transition-all ${
                      mode === 'login'
                        ? 'bg-emerald-700 text-white shadow-sm'
                        : 'text-slate-600 hover:text-slate-900'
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
                    className={`py-2 rounded-xl text-[13.5px] font-bold transition-all ${
                      mode === 'register'
                        ? 'bg-emerald-700 text-white shadow-sm'
                        : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {t('registerTab')}
                  </button>
                </div>

              {mode === 'login' ? (
                <form
                  onSubmit={(e) => void handleLogin(e)}
                  className="space-y-3"
                >
                  <div>
                    <label className="block text-[12px] font-semibold text-slate-700 mb-1">{t('identifierLabel')}</label>
                    <div className="relative flex items-center">
                      <span className="material-symbols-outlined text-[18px] text-emerald-700/70 absolute left-3 pointer-events-none">
                        badge
                      </span>
                      <input
                        type="text"
                        value={identifier}
                        onChange={(e) => setIdentifier(e.target.value)}
                        placeholder="MH20260001"
                        className="w-full rounded-xl border border-slate-200 bg-slate-50/70 focus:bg-white focus:border-emerald-600 focus:ring-2 focus:ring-emerald-500/20 pl-9 pr-3 py-2.5 text-[14px] transition-all"
                      />
                    </div>
                  </div>
                  <div>
                    <label className="block text-[12px] font-semibold text-slate-700 mb-1">{t('passwordLabel')}</label>
                    <div className="relative flex items-center">
                      <span className="material-symbols-outlined text-[18px] text-emerald-700/70 absolute left-3 pointer-events-none">
                        lock
                      </span>
                      <input
                        type={showPass ? 'text' : 'password'}
                        value={loginPassword}
                        onChange={(e) => setLoginPassword(e.target.value)}
                        placeholder="••••"
                        className="w-full rounded-xl border border-slate-200 bg-slate-50/70 focus:bg-white focus:border-emerald-600 focus:ring-2 focus:ring-emerald-500/20 pl-9 pr-10 py-2.5 text-[14px] transition-all"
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
                    style={{ background: 'linear-gradient(135deg, #15803D 0%, #0D9488 100%)' }}
                    className="w-full py-2.5 rounded-xl text-white text-[14px] font-bold disabled:opacity-50 shadow-md shadow-emerald-900/20 hover:shadow-lg active:scale-[0.99] transition-all"
                  >
                    {busy ? '...' : t('loginBtn')}
                  </button>

                  <button
                    type="button"
                    onClick={() => {
                      setIdentifier('MH20260001');
                      setLoginPassword('1234');
                    }}
                    className="w-full text-center py-2 rounded-xl bg-emerald-50/90 border border-emerald-200/70 text-emerald-800 text-[12px] font-semibold hover:bg-emerald-100/80 transition-colors"
                  >
                    ⚡{' '}
                    {lang === 'mr'
                      ? 'डेमो नागरिक भरा (MH20260001 / 1234)'
                      : 'Fill Demo Citizen (MH20260001 / 1234)'}
                  </button>
                </form>
              ) : (
                <form
                  onSubmit={(e) => void handleRegister(e)}
                  className="space-y-3"
                >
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
                    style={{ background: 'linear-gradient(135deg, #15803D 0%, #0D9488 100%)' }}
                    className="w-full py-2.5 rounded-xl text-white text-[14px] font-bold disabled:opacity-50 shadow-md shadow-emerald-900/20"
                  >
                    {busy ? '...' : t('registerBtn')}
                  </button>
                </form>
              )}
              </div>

              {/* Minimal Guest Entry Strip */}
              <div className="flex items-center gap-3 text-[11px] font-semibold tracking-wider text-slate-400">
                <div className="flex-1 h-px bg-slate-200" />
                <span>{lang === 'mr' ? 'किंवा' : 'OR'}</span>
                <div className="flex-1 h-px bg-slate-200" />
              </div>

              <div className="flex items-center gap-2 bg-white/90 p-1.5 rounded-2xl border border-emerald-950/10 shadow-xs">
                <select
                  aria-label="Guest Ward"
                  value={guestWard}
                  onChange={(e) => setGuestWard(Number(e.target.value))}
                  className="rounded-xl border border-slate-200 bg-slate-50 text-[12.5px] py-2 pl-3 pr-7 font-semibold text-slate-700 shrink-0"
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
                  className="flex-1 py-2 px-3 rounded-xl bg-gradient-to-r from-amber-50 to-orange-50 hover:from-amber-100 hover:to-orange-100 border border-amber-200/80 text-amber-950 text-[13px] font-bold flex items-center justify-center gap-1.5 transition-all"
                >
                  <span className="material-symbols-outlined text-[17px] text-amber-700">person_play</span>
                  <span>{lang === 'mr' ? 'अतिथी म्हणून पुढे जा' : 'Continue as Guest'}</span>
                  <span className="material-symbols-outlined text-[16px]">arrow_forward</span>
                </button>
              </div>
            </>
          )}
        </div>

        {/* Clean Trust & Helpline Footer */}
        <footer className="px-5 py-3 bg-white/70 border-t border-slate-200/80 flex items-center justify-between text-[11px] text-slate-500">
          <span className="inline-flex items-center gap-1">
            <span className="material-symbols-outlined text-[14px] text-emerald-700">verified_user</span>
            {lang === 'mr' ? 'अधिकृत ग्राम पोर्टल' : 'Verified Gram Portal'}
          </span>
          <span>
            {lang === 'mr' ? 'हेल्पलाईन:' : 'Helpline:'}{' '}
            <span className="font-metric font-bold text-emerald-800">{helplinePhone}</span>
          </span>
        </footer>
      </div>
    </div>
  );
};
