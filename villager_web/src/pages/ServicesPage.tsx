import React from 'react';
import { useLanguage } from '../context/LanguageContext';
import type { AppRoute } from '../types/database';

interface ServicesPageProps {
  helplinePhone: string;
  onNavigate: (route: AppRoute) => void;
}

export const ServicesPage: React.FC<ServicesPageProps> = ({ helplinePhone, onNavigate }) => {
  const { lang, t } = useLanguage();

  const items: Array<{ route: AppRoute; icon: string; bg: string; fg: string; mr: string; en: string; subMr: string; subEn: string }> = [
    {
      route: 'complaints',
      icon: 'campaign',
      bg: 'bg-tile-rose',
      fg: 'text-tile-rose-accent',
      mr: 'तक्रार नोंदवा व स्थिती पहा',
      en: 'File & Track Complaints',
      subMr: 'रस्ते, पाणी, लाईट, कचरा तक्रारी',
      subEn: 'Roads, water, streetlight & sanitation',
    },
    {
      route: 'certificates',
      icon: 'description',
      bg: 'bg-tile-sky',
      fg: 'text-tile-sky-accent',
      mr: 'दाखला अर्ज व स्थिती',
      en: 'Certificates & Tracking',
      subMr: 'जन्म, मृत्यू, रहिवासी, नमुना ८अ व ई-दाखला',
      subEn: 'Birth, Death, Residence, Namuna 8A & PDF download',
    },
    {
      route: 'signing',
      icon: 'draw',
      bg: 'bg-tile-mint',
      fg: 'text-primary',
      mr: 'दस्तऐवज डिजिटल स्वाक्षरी (E-Sign)',
      en: 'Digital Document Signing (E-Sign)',
      subMr: 'सरपंच, ग्रामसेवक व तलाठी सहीसाठी अर्ज पाठवा',
      subEn: 'Get Sarpanch, Gram Sevak & Talathi e-signatures',
    },
    {
      route: 'tax',
      icon: 'receipt_long',
      bg: 'bg-tile-amber',
      fg: 'text-tile-amber-accent',
      mr: 'घरपट्टी व पाणीपट्टी भरणा (UPI)',
      en: 'House & Water Tax Payment (UPI)',
      subMr: 'ऑनलाईन कर पहा, UPI ने भरा व पावती डाउनलोड करा',
      subEn: 'Check property dues, pay via UPI & download receipt',
    },
    {
      route: 'verify',
      icon: 'verified_user',
      bg: 'bg-tile-sky',
      fg: 'text-tile-sky-accent',
      mr: 'दस्तऐवज QR / प्रमाणपत्र पडताळणी',
      en: 'Verify Certificate / QR Hash',
      subMr: 'अधिकृत दाखला, ई-स्वाक्षरी व कर पावती तपासा',
      subEn: 'Public authenticity check for PDFs & receipts',
    },
    {
      route: 'emergency',
      icon: 'emergency',
      bg: 'bg-tile-rose',
      fg: 'text-error',
      mr: 'आपत्कालीन सेवा (रुग्णालय / पोलीस / अग्निशमन)',
      en: 'Emergency Services & Helplines',
      subMr: 'डॉक्टर, शासकीय रुग्णालय, पोलीस व फायर ब्रिगेड नंबर',
      subEn: 'Live Hospitals, Doctors, Police & Fire numbers',
    },
    {
      route: 'schemes',
      icon: 'eco',
      bg: 'bg-tile-mint',
      fg: 'text-tile-mint-accent',
      mr: 'शासकीय योजना व पात्रता',
      en: 'Govt Schemes & Eligibility',
      subMr: 'PM आवास, PM किसान, कुसुम सौर पंप',
      subEn: 'PM Awas, PM Kisan, Kusum Solar',
    },
    {
      route: 'works',
      icon: 'account_balance',
      bg: 'bg-tile-amber',
      fg: 'text-tile-amber-accent',
      mr: 'ग्रामपंचायत निधी व विकास कामे',
      en: 'Village Funds & Public Works',
      subMr: 'प्राप्त निधी, खर्च आणि चालू कामे',
      subEn: 'Budget transparency & work progress',
    },
    {
      route: 'sabha',
      icon: 'groups',
      bg: 'bg-primary-container',
      fg: 'text-primary',
      mr: 'ग्रामसभा वेळापत्रक व निर्णय',
      en: 'Gram Sabha & Resolutions',
      subMr: 'आगामी बैठका, अजेंडा व मंजूर ठराव',
      subEn: 'Upcoming meetings & resolutions',
    },
    {
      route: 'waste',
      icon: 'delete_sweep',
      bg: 'bg-info-container',
      fg: 'text-info',
      mr: 'कचरा संकलन वेळापत्रक',
      en: 'Waste Collection Schedule',
      subMr: 'प्रत्येक वॉर्डनुसार घंटागाडी वेळ',
      subEn: 'Ward-wise daily Ghanta Gadi timing',
    },
    {
      route: 'notices',
      icon: 'notifications',
      bg: 'bg-warning-container',
      fg: 'text-warning',
      mr: 'महत्त्वाच्या सूचना व अलर्ट',
      en: 'Notices & Alerts',
      subMr: 'पाणीपुरवठा व ग्रामपंचायत घोषणा',
      subEn: 'Water shutdowns & announcements',
    },
  ];

  return (
    <div className="p-4 flex flex-col gap-3">
      <div>
        <h1 className="text-[20px] font-bold text-on-surface">{t('servicesTitle')}</h1>
        <p className="text-[12px] text-on-surface-variant">{t('servicesSub')}</p>
      </div>

      <div className="flex flex-col gap-2.5">
        {items.map((it) => (
          <button
            key={it.route}
            type="button"
            onClick={() => onNavigate(it.route)}
            className="text-left bg-surface-container border border-outline rounded-lg p-3 shadow-sm flex items-center gap-3 active:scale-[0.99] transition-transform"
          >
            <div className={`w-11 h-11 rounded-full flex items-center justify-center shrink-0 ${it.bg} ${it.fg}`}>
              <span className="material-symbols-outlined ms-filled text-[22px]">{it.icon}</span>
            </div>
            <div className="flex-1 min-w-0">
              <div className="text-[15px] font-semibold text-on-surface">{lang === 'mr' ? it.mr : it.en}</div>
              <div className="text-[12px] text-on-surface-variant truncate">{lang === 'mr' ? it.subMr : it.subEn}</div>
            </div>
            <span className="material-symbols-outlined text-muted text-[20px]">chevron_right</span>
          </button>
        ))}
      </div>

      {/* Panchayat Helpline Card */}
      <div className="bg-primary-container border border-outline rounded-lg p-3.5 flex items-center justify-between gap-2 mt-1">
        <div>
          <div className="text-[13px] font-bold text-primary-dark">
            {lang === 'mr' ? 'ग्रामपंचायत हेल्पलाइन (अवसरी खुर्द)' : 'Grampanchayat Helpline'}
          </div>
          <div className="text-[12px] font-metric text-on-surface-variant">{helplinePhone}</div>
        </div>
        <a
          href={`tel:${helplinePhone}`}
          className="px-3.5 py-2 rounded-full bg-primary text-on-primary text-[12px] font-semibold inline-flex items-center gap-1"
        >
          <span className="material-symbols-outlined text-[16px]">call</span>
          {t('callDept')}
        </a>
      </div>
    </div>
  );
};
