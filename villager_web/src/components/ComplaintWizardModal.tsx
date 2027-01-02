import React, { useEffect, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { createCitizenComplaint, getCitizenProfile } from '../services/dataService';
import { isVoiceInputSupported, startVoiceInput } from '../services/voiceService';
import type { Complaint, ComplaintCategory } from '../types/database';

interface ComplaintWizardModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (complaint: Complaint) => void;
}

const CATEGORIES: Array<{ id: ComplaintCategory; mr: string; en: string; icon: string }> = [
  { id: 'Road', mr: 'रस्ते व पायाभूत सुविधा', en: 'Road & Potholes', icon: 'add_road' },
  { id: 'Water Supply', mr: 'पाणी पुरवठा', en: 'Water Supply', icon: 'water_drop' },
  { id: 'Sanitation', mr: 'कचरा संकलन', en: 'Garbage & Sanitation', icon: 'delete' },
  { id: 'Street Light', mr: 'वीज / रस्त्यावरील दिवे', en: 'Street Lights', icon: 'lightbulb' },
  { id: 'Drainage', mr: 'गटार व स्वच्छता', en: 'Drainage & Hygiene', icon: 'cleaning_services' },
  { id: 'Other', mr: 'इतर समस्या', en: 'Other Issue', icon: 'more_horiz' },
];

export const ComplaintWizardModal: React.FC<ComplaintWizardModalProps> = ({ open, onClose, onCreated }) => {
  const { lang, t } = useLanguage();
  const profile = getCitizenProfile();
  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [category, setCategory] = useState<ComplaintCategory>('Street Light');
  const [ward, setWard] = useState<number>(profile.ward || 3);
  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [locationText, setLocationText] = useState('');
  const [citizenName, setCitizenName] = useState(profile.full_name);
  const [citizenPhone, setCitizenPhone] = useState(profile.phone);
  const [photoDataUrl, setPhotoDataUrl] = useState<string | undefined>(undefined);
  const [createdTicket, setCreatedTicket] = useState<Complaint | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');

  useEffect(() => {
    if (!open) return;
    const latest = getCitizenProfile();
    setCitizenName(latest.full_name);
    setCitizenPhone(latest.phone);
    setWard(latest.ward || 3);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  const handlePhotoChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setErrorMsg(lang === 'mr' ? 'फोटो ५ MB पेक्षा लहान असावा.' : 'Photo must be smaller than 5 MB.');
      return;
    }
    setErrorMsg('');
    const reader = new FileReader();
    reader.onload = () => setPhotoDataUrl(String(reader.result));
    reader.readAsDataURL(file);
  };

  const handleDetectGps = () => {
    if ('geolocation' in navigator) {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setLocationText(
            `${lang === 'mr' ? 'अवसरी खुर्द, वॉर्ड' : 'Awasari Khurd, Ward'} ${ward} (${pos.coords.latitude.toFixed(4)}, ${pos.coords.longitude.toFixed(4)})`
          );
        },
        () => {
          setLocationText(`${lang === 'mr' ? 'अवसरी खुर्द, वॉर्ड' : 'Awasari Khurd, Ward'} ${ward}`);
        },
        { timeout: 3000 }
      );
    } else {
      setLocationText(`${lang === 'mr' ? 'अवसरी खुर्द, वॉर्ड' : 'Awasari Khurd, Ward'} ${ward}`);
    }
  };

  const handleNext = () => {
    setErrorMsg('');
    if (step === 2 && !description.trim()) {
      setErrorMsg(lang === 'mr' ? 'कृपया समस्येचे वर्णन लिहा.' : 'Please enter a brief description.');
      return;
    }
    setStep((s) => (s === 1 ? 2 : 3));
  };

  const handleSubmit = async () => {
    setErrorMsg('');
    if (!citizenName.trim() || !citizenPhone.trim()) {
      setErrorMsg(lang === 'mr' ? 'कृपया नाव आणि मोबाईल नंबर भरा.' : 'Please enter your name and phone number.');
      return;
    }
    setSubmitting(true);
    try {
      const created = await createCitizenComplaint({
        citizen_name: citizenName.trim(),
        citizen_phone: citizenPhone.trim(),
        ward,
        location_text: locationText.trim() || `${lang === 'mr' ? 'वॉर्ड' : 'Ward'} ${ward}`,
        category,
        title: title.trim() || description.trim().slice(0, 55),
        description: description.trim(),
        photoDataUrl,
        lang,
      });
      setCreatedTicket(created);
      setStep(4);
      onCreated(created);
    } catch {
      setErrorMsg(lang === 'mr' ? 'तक्रार नोंदवताना त्रुटी आली. कृपया पुन्हा प्रयत्न करा.' : 'Failed to submit complaint. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  const resetAndClose = () => {
    setStep(1);
    setTitle('');
    setDescription('');
    setLocationText('');
    setPhotoDataUrl(undefined);
    setCreatedTicket(null);
    setErrorMsg('');
    onClose();
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-center items-end bg-black/40"
      onClick={(e) => {
        if (e.target === e.currentTarget) resetAndClose();
      }}
    >
      <div className="w-full max-w-[430px] bg-surface-container rounded-t-xl max-h-[90vh] flex flex-col">
        <div className="px-4 py-3 border-b border-outline flex items-center justify-between">
          <h2 className="text-[16px] font-bold text-on-surface">
            {lang === 'mr' ? 'नवी तक्रार नोंदवा' : 'File New Complaint'}
          </h2>
          <button
            type="button"
            aria-label={t('close')}
            onClick={resetAndClose}
            className="w-9 h-9 rounded-full bg-surface text-on-surface-variant flex items-center justify-center"
          >
            <span className="material-symbols-outlined text-[20px]">close</span>
          </button>
        </div>

        {step < 4 && (
          <div className="px-4 py-2.5 bg-surface border-b border-outline grid grid-cols-3 gap-2 text-center text-[12px] font-semibold">
            {[
              { n: 1, mr: '१. प्रकार', en: '1. Category' },
              { n: 2, mr: '२. माहिती', en: '2. Details' },
              { n: 3, mr: '३. फोटो व सबमिट', en: '3. Photo & Submit' },
            ].map((s) => (
              <div
                key={s.n}
                className={`py-1.5 rounded-full ${
                  step >= s.n ? 'bg-primary text-on-primary' : 'bg-surface-container text-muted border border-outline'
                }`}
              >
                {lang === 'mr' ? s.mr : s.en}
              </div>
            ))}
          </div>
        )}

        <div className="p-4 overflow-y-auto flex-1 space-y-3">
          {step === 1 && (
            <div className="space-y-2">
              <p className="text-[13px] font-semibold text-on-surface-variant">
                {lang === 'mr' ? 'समस्येचा प्रकार निवडा:' : 'Select Problem Category:'}
              </p>
              <div className="grid grid-cols-2 gap-2.5">
                {CATEGORIES.map((c) => {
                  const selected = category === c.id;
                  return (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => setCategory(c.id)}
                      className={`p-3 rounded-lg border text-left flex items-center gap-2.5 transition-colors ${
                        selected
                          ? 'bg-primary-container border-primary text-primary font-semibold'
                          : 'bg-surface-container border-outline text-on-surface'
                      }`}
                    >
                      <span className="material-symbols-outlined text-[20px]">{c.icon}</span>
                      <span className="text-[13px] leading-snug">{lang === 'mr' ? c.mr : c.en}</span>
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-3">
              <div>
                <label className="block text-[12px] font-semibold text-on-surface-variant mb-1">
                  {lang === 'mr' ? 'वॉर्ड निवडा *' : 'Select Ward *'}
                </label>
                <select
                  value={ward}
                  onChange={(e) => setWard(Number(e.target.value))}
                  className="w-full rounded-md border-outline text-[14px]"
                >
                  {[1, 2, 3, 4, 5, 6].map((w) => (
                    <option key={w} value={w}>
                      {lang === 'mr' ? `वॉर्ड ${w}` : `Ward ${w}`}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-[12px] font-semibold text-on-surface-variant">
                    {lang === 'mr' ? 'ठिकाण / जवळची खूण' : 'Location / Landmark'}
                  </label>
                  <button
                    type="button"
                    onClick={handleDetectGps}
                    className="text-[11.5px] text-primary font-semibold inline-flex items-center gap-0.5"
                  >
                    <span className="material-symbols-outlined text-[14px]">my_location</span>
                    {lang === 'mr' ? 'GPS लोकेशन' : 'Detect GPS'}
                  </button>
                </div>
                <input
                  type="text"
                  value={locationText}
                  onChange={(e) => setLocationText(e.target.value)}
                  placeholder={lang === 'mr' ? 'उदा. मंदिराजवळ, मुख्य रस्ता' : 'e.g. Near Temple, Main Road'}
                  className="w-full rounded-md border-outline text-[14px]"
                />
              </div>
              <div>
                <label className="block text-[12px] font-semibold text-on-surface-variant mb-1">
                  {lang === 'mr' ? 'तक्रारीचा विषय' : 'Short Title'}
                </label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder={lang === 'mr' ? 'उदा. स्ट्रीट लाईट बंद आहे' : 'e.g. Street light not working'}
                  className="w-full rounded-md border-outline text-[14px]"
                />
              </div>
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-[12px] font-semibold text-on-surface-variant">
                    {lang === 'mr' ? 'तक्रारीचे वर्णन *' : 'Complaint Description *'}
                  </label>
                  {isVoiceInputSupported() && (
                    <button
                      type="button"
                      onClick={() => startVoiceInput(lang, (txt) => setDescription((p) => (p ? `${p} ${txt}` : txt)))}
                      className="text-[12px] text-primary font-semibold inline-flex items-center gap-1"
                    >
                      <span className="material-symbols-outlined text-[15px]">mic</span>
                      {lang === 'mr' ? 'आवाजाने बोला' : 'Voice'}
                    </button>
                  )}
                </div>
                <textarea
                  rows={3}
                  maxLength={500}
                  value={description}
                  onChange={(e) => {
                    setDescription(e.target.value);
                    if (errorMsg) setErrorMsg('');
                  }}
                  placeholder={lang === 'mr' ? 'समस्येची सविस्तर माहिती लिहा...' : 'Describe the issue clearly...'}
                  className="w-full rounded-md border-outline text-[14px]"
                />
                <div className="text-right text-[11px] text-muted">{description.length}/500</div>
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-3">
              <div>
                <label className="block text-[12px] font-semibold text-on-surface-variant mb-1">
                  {lang === 'mr' ? 'अर्जदाराचे नाव *' : 'Citizen Name *'}
                </label>
                <input
                  type="text"
                  value={citizenName}
                  onChange={(e) => setCitizenName(e.target.value)}
                  className="w-full rounded-md border-outline text-[14px]"
                />
              </div>
              <div>
                <label className="block text-[12px] font-semibold text-on-surface-variant mb-1">
                  {lang === 'mr' ? 'मोबाईल नंबर * (SMS अपडेटसाठी)' : 'Phone Number * (for SMS alerts)'}
                </label>
                <input
                  type="tel"
                  value={citizenPhone}
                  onChange={(e) => setCitizenPhone(e.target.value)}
                  className="w-full rounded-md border-outline text-[14px]"
                />
              </div>
              <div>
                <label className="block text-[12px] font-semibold text-on-surface-variant mb-1">
                  {lang === 'mr' ? 'फोटो अपलोड करा (ऐच्छिक)' : 'Attach Field Photo (Optional)'}
                </label>
                {photoDataUrl ? (
                  <div className="relative rounded-lg overflow-hidden border border-outline">
                    <img src={photoDataUrl} alt="Preview" className="w-full h-36 object-cover" />
                    <button
                      type="button"
                      onClick={() => setPhotoDataUrl(undefined)}
                      className="absolute top-2 right-2 px-2.5 py-1 rounded-full bg-black/60 text-white text-[11px] font-semibold"
                    >
                      {lang === 'mr' ? 'काढा' : 'Remove'}
                    </button>
                  </div>
                ) : (
                  <label className="flex flex-col items-center justify-center p-4 rounded-lg border-2 border-dashed border-outline-variant bg-surface cursor-pointer">
                    <span className="material-symbols-outlined text-primary text-[28px]">add_a_photo</span>
                    <span className="text-[12px] text-on-surface-variant mt-1">
                      {lang === 'mr' ? 'कॅमेरा किंवा गॅलरीतून फोटो निवडा' : 'Choose photo from camera or gallery'}
                    </span>
                    <input type="file" accept="image/*" onChange={handlePhotoChange} className="hidden" />
                  </label>
                )}
              </div>
            </div>
          )}

          {step === 4 && createdTicket && (
            <div className="py-4 text-center space-y-3">
              <div className="w-16 h-16 rounded-full bg-success-container text-success mx-auto flex items-center justify-center">
                <span className="material-symbols-outlined ms-filled text-[36px]">check_circle</span>
              </div>
              <h3 className="text-[18px] font-bold text-on-surface">
                {lang === 'mr' ? 'तक्रार नोंदली गेली!' : 'Complaint Registered!'}
              </h3>
              <p className="text-[13px] text-on-surface-variant">
                {lang === 'mr'
                  ? 'तुमची तक्रार थेट ग्रामपंचायत डॅशबोर्डवर पाठवली गेली आहे.'
                  : 'Your complaint is now live on the Panchayat Admin Dashboard.'}
              </p>
              <div className="bg-surface border border-outline rounded-lg p-3 text-left text-[13px] space-y-1">
                <div>
                  <span className="text-muted">{lang === 'mr' ? 'तक्रार क्रमांक:' : 'Ticket ID:'}</span>{' '}
                  <b className="font-metric text-primary">{createdTicket.ticket_number}</b>
                </div>
                <div>
                  <span className="text-muted">{lang === 'mr' ? 'विभाग:' : 'Department:'}</span>{' '}
                  <b>{createdTicket.assigned_department}</b>
                </div>
              </div>
              <button
                type="button"
                onClick={resetAndClose}
                className="w-full py-2.5 rounded-md bg-primary text-on-primary font-semibold text-[14px]"
              >
                {lang === 'mr' ? 'पूर्ण' : 'Done'}
              </button>
            </div>
          )}

          {errorMsg && (
            <div className="rounded-md bg-error-container text-error px-3 py-2 text-[12.5px] font-semibold">
              {errorMsg}
            </div>
          )}
        </div>

        {step < 4 && (
          <div className="p-3 border-t border-outline flex items-center gap-2">
            {step > 1 && (
              <button
                type="button"
                onClick={() => {
                  setErrorMsg('');
                  setStep((s) => (s === 3 ? 2 : 1));
                }}
                className="flex-1 py-2.5 rounded-md border border-outline text-on-surface font-semibold text-[14px]"
              >
                {t('back')}
              </button>
            )}
            {step < 3 ? (
              <button
                type="button"
                onClick={handleNext}
                className="flex-1 py-2.5 rounded-md bg-primary text-on-primary font-semibold text-[14px]"
              >
                {t('next')} →
              </button>
            ) : (
              <button
                type="button"
                disabled={submitting}
                onClick={() => void handleSubmit()}
                className="flex-1 py-2.5 rounded-md bg-primary text-on-primary font-semibold text-[14px] disabled:opacity-60"
              >
                {submitting ? '...' : t('submit')}
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
