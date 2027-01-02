import React, { useEffect, useRef, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import {
  createCitizenComplaint,
  getCitizenProfile,
  transcribeVoiceAudio,
  triageVoiceComplaint,
  type AITriageResult,
} from '../services/dataService';
import {
  isVoiceInputSupported,
  isWhisperRecordingSupported,
  speakText,
  startAudioRecording,
  startVoiceInput,
} from '../services/voiceService';
import type { Complaint, LangCode } from '../types/database';

interface VoiceComplaintModalProps {
  open: boolean;
  onClose: () => void;
  onCreated: (complaint: Complaint) => void;
}

export const VoiceComplaintModal: React.FC<VoiceComplaintModalProps> = ({ open, onClose, onCreated }) => {
  const { lang, t } = useLanguage();
  const profile = getCitizenProfile();
  // Default speech recognition to Marathi (mr-IN) so Marathi speakers get Devanagari text even in English UI
  const [voiceLang, setVoiceLang] = useState<LangCode>('mr');
  const [transcript, setTranscript] = useState('');
  const [listening, setListening] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [triage, setTriage] = useState<AITriageResult | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const stopRef = useRef<(() => void) | null>(null);
  const latestTextRef = useRef('');

  useEffect(() => {
    if (!open) {
      stopRef.current?.();
      stopRef.current = null;
      setListening(false);
      setTranscribing(false);
      return;
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  const voiceSupported = isVoiceInputSupported();

  const handleToggleListen = () => {
    if (listening) {
      stopRef.current?.();
      stopRef.current = null;
      setListening(false);
      return;
    }

    setError('');
    setListening(true);
    latestTextRef.current = '';

    // Prefer high-accuracy Marathi STT via MediaRecorder when available
    if (isWhisperRecordingSupported()) {
      stopRef.current = startAudioRecording(
        async (audioB64, mimeType) => {
          stopRef.current = null;
          setListening(false);
          setTranscribing(true);
          try {
            const res = await transcribeVoiceAudio(audioB64, mimeType, voiceLang);
            const cleanText = res.text.trim();
            if (cleanText) {
              setTranscript(cleanText);
              const aiRes = await triageVoiceComplaint(cleanText);
              setTriage(aiRes);
            } else {
              setError(lang === 'mr' ? 'आवाज स्पष्ट ऐकू आला नाही. पुन्हा प्रयत्न करा.' : 'Could not hear clearly. Please try again.');
            }
          } catch (err) {
            setError(
              err instanceof Error
                ? err.message
                : lang === 'mr'
                  ? 'आवाज रूपांतरण उपलब्ध नाही. कृपया खाली टाइप करा.'
                  : 'Speech transcription unavailable. Please type your complaint below.'
            );
          } finally {
            setTranscribing(false);
          }
        },
        (errCode) => {
          stopRef.current = null;
          setListening(false);
          setTranscribing(false);
          if (errCode === 'not-allowed') {
            setError(
              lang === 'mr'
                ? 'माइकची परवानगी नाकारली आहे. ब्राउझर सेटिंगमधून Microphone Allow करा.'
                : 'Microphone permission denied. Allow microphone access in browser settings.'
            );
          } else {
            setError(lang === 'mr' ? 'माइक रेकॉर्डिंग त्रुटी. कृपया पुन्हा प्रयत्न करा.' : 'Microphone error. Please try again.');
          }
        }
      );
      return;
    }

    // Fallback to browser Web Speech API
    stopRef.current = startVoiceInput(
      voiceLang,
      (txt) => {
        latestTextRef.current = txt;
        setTranscript(txt);
      },
      async (errCode) => {
        stopRef.current = null;
        setListening(false);
        if (errCode === 'not-allowed') {
          setError(
            lang === 'mr'
              ? 'माइकची परवानगी नाकारली आहे. ब्राउझर सेटिंगमधून Microphone Allow करा.'
              : 'Microphone permission denied. Allow microphone access in browser settings.'
          );
          return;
        }
        const captured = latestTextRef.current.trim();
        if (captured) {
          const res = await triageVoiceComplaint(captured);
          setTriage(res);
        }
      },
      { continuous: true }
    );
  };

  const handleAnalyzeText = async () => {
    const clean = transcript.trim();
    if (!clean) {
      setError(lang === 'mr' ? 'कृपया तक्रार बोला किंवा टाइप करा.' : 'Please speak or type your complaint.');
      return;
    }
    setError('');
    try {
      const res = await triageVoiceComplaint(clean);
      setTriage(res);
    } catch {
      setError(lang === 'mr' ? 'विश्लेषण करताना त्रुटी आली.' : 'Could not analyze complaint. You can still submit.');
    }
  };

  const handleSubmit = async () => {
    const clean = transcript.trim();
    if (!clean) return;
    setError('');
    setSubmitting(true);
    try {
      const analysed = triage || (await triageVoiceComplaint(clean));
      const created = await createCitizenComplaint({
        citizen_name: profile.full_name,
        citizen_phone: profile.phone,
        ward: analysed.detected_ward || profile.ward || 1,
        location_text: `${lang === 'mr' ? 'वॉर्ड' : 'Ward'} ${analysed.detected_ward || profile.ward || 1}`,
        category: analysed.category,
        title: lang === 'mr' ? analysed.marathi_summary || clean.slice(0, 50) : analysed.english_summary || clean.slice(0, 50),
        description: clean,
        lang,
      });
      speakText(
        lang === 'mr'
          ? `तुमची तक्रार ${created.ticket_number} नोंदवली आहे.`
          : `Your complaint ${created.ticket_number} has been registered.`,
        lang
      );
      onCreated(created);
      setTranscript('');
      setTriage(null);
      onClose();
    } catch {
      setError(lang === 'mr' ? 'तक्रार नोंदवताना त्रुटी आली. कृपया पुन्हा प्रयत्न करा.' : 'Failed to submit complaint. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex justify-center items-end bg-black/45"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-full max-w-[430px] bg-surface-container rounded-t-xl p-4 space-y-3 border-t border-outline">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-[16px] font-bold text-on-surface">{t('voiceReportBtn')}</h3>
            <p className="text-[12px] text-muted">{t('voiceReportSub')}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('close')}
            className="w-8 h-8 rounded-full bg-surface flex items-center justify-center"
          >
            <span className="material-symbols-outlined text-[18px]">close</span>
          </button>
        </div>

        <div className="flex flex-col items-center gap-2 py-1">
          <div className="inline-flex rounded-full bg-surface border border-outline p-0.5 text-[11.5px] font-bold">
            <button
              type="button"
              onClick={() => setVoiceLang('mr')}
              className={`px-3 py-1 rounded-full transition-colors ${
                voiceLang === 'mr' ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
              }`}
            >
              मराठी बोला (mr-IN)
            </button>
            <button
              type="button"
              onClick={() => setVoiceLang('en')}
              className={`px-3 py-1 rounded-full transition-colors ${
                voiceLang === 'en' ? 'bg-primary text-on-primary' : 'text-on-surface-variant'
              }`}
            >
              Speak English (en-IN)
            </button>
          </div>

          <button
            type="button"
            disabled={!voiceSupported || transcribing}
            onClick={handleToggleListen}
            className={`w-20 h-20 rounded-full flex flex-col items-center justify-center shadow-md transition-transform active:scale-95 ${
              listening
                ? 'bg-error text-white animate-pulse'
                : transcribing
                  ? 'bg-amber-600 text-white'
                  : voiceSupported
                    ? 'bg-primary text-on-primary'
                    : 'bg-surface border border-outline text-muted'
            }`}
          >
            <span className="material-symbols-outlined text-[32px]">
              {transcribing ? 'hourglass_top' : listening ? 'stop' : 'mic'}
            </span>
            <span className="text-[10px] font-bold">
              {transcribing
                ? voiceLang === 'mr'
                  ? 'रूपांतरण...'
                  : 'Transcribing'
                : listening
                  ? voiceLang === 'mr'
                    ? 'थांबा (Stop)'
                    : 'Stop'
                  : voiceLang === 'mr'
                    ? 'मराठी बोला'
                    : 'Speak'}
            </span>
          </button>
          {transcribing && (
            <p className="text-[11px] text-primary font-semibold text-center">
              {voiceLang === 'mr'
                ? 'आवाज मराठीत लिहीत आहे...'
                : 'Converting speech to text...'}
            </p>
          )}
          {!voiceSupported && (
            <p className="text-[11px] text-muted text-center">
              {lang === 'mr'
                ? 'या ब्राउझरमध्ये थेट माइक उपलब्ध नाही — खाली मराठी/इंग्रजीत टाइप करा.'
                : 'Browser SpeechRecognition unavailable — type your issue below and tap Analyze.'}
            </p>
          )}
        </div>

        <textarea
          rows={3}
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
          placeholder={
            lang === 'mr'
              ? 'उदा. वॉर्ड ३ मध्ये मुख्य पाईपलाईन फुटली आहे आणि पाणी वाया जात आहे...'
              : 'e.g. Water pipeline broken in Ward 3 near school...'
          }
          className="w-full rounded-lg border border-outline bg-surface p-2.5 text-[13px] text-on-surface"
        />

        {error && <p className="text-[12px] text-error font-semibold">{error}</p>}

        {triage && (
          <div className="rounded-lg bg-primary-container/60 border border-outline p-3 space-y-1 text-[12.5px]">
            <div className="font-bold text-primary">
              ✨ AI {lang === 'mr' ? 'वर्गीकरण तयार:' : 'Auto-Classified:'}
            </div>
            <div>
              <span className="text-muted">{lang === 'mr' ? 'विभाग:' : 'Department:'}</span>{' '}
              <b>{triage.assigned_department}</b> ({triage.category})
            </div>
            <div>
              <span className="text-muted">{lang === 'mr' ? 'प्राधान्य व प्रभाग:' : 'Priority & Ward:'}</span>{' '}
              <b>{triage.priority}</b> • Ward {triage.detected_ward}
            </div>
          </div>
        )}

        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => void handleAnalyzeText()}
            className="flex-1 py-2.5 rounded-lg border border-primary text-primary text-[13px] font-bold bg-surface"
          >
            {lang === 'mr' ? 'AI तपासणी करा' : 'Analyze with AI'}
          </button>
          <button
            type="button"
            disabled={submitting || !transcript.trim()}
            onClick={() => void handleSubmit()}
            className="flex-1 py-2.5 rounded-lg bg-primary text-on-primary text-[13px] font-bold disabled:opacity-50"
          >
            {submitting ? '...' : t('submit')}
          </button>
        </div>
      </div>
    </div>
  );
};
