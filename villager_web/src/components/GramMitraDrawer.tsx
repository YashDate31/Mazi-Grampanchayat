import React, { useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { askGramMitra, isGroqEnabled } from '../services/aiService';
import type { VillageSnapshot } from '../services/dataService';
import { isVoiceInputSupported, speakText, startVoiceInput } from '../services/voiceService';

interface Message {
  role: 'user' | 'bot';
  text: string;
}

interface GramMitraDrawerProps {
  open: boolean;
  onClose: () => void;
  snapshot: VillageSnapshot;
}

export const GramMitraDrawer: React.FC<GramMitraDrawerProps> = ({ open, onClose, snapshot }) => {
  const { lang, t } = useLanguage();
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);

  if (!open) return null;

  const welcomeText =
    lang === 'mr'
      ? 'नमस्कार! मी ग्राम मित्र AI आहे. तक्रार क्रमांक (उदा. 0487), सरकारी योजना, पाणीपुरवठा सूचना किंवा गावातील विकासकामांबद्दल विचारा.'
      : 'Namaskar! I am Gram Mitra AI. Ask me about complaint ticket status (e.g. 0487), welfare schemes, water notices, or village works.';
  const displayedMessages = messages.length ? messages : [{ role: 'bot' as const, text: welcomeText }];

  const sendQuery = async (text: string) => {
    const q = text.trim();
    if (!q || loading) return;
    setInput('');
    const nextHistory = [...messages, { role: 'user' as const, text: q }];
    setMessages(nextHistory);
    setLoading(true);
    const reply = await askGramMitra(q, lang, snapshot, messages);
    setMessages((prev) => [...prev, { role: 'bot', text: reply }]);
    setLoading(false);
  };

  const quickChips =
    lang === 'mr'
      ? ['तक्रार 0487 स्थिती', 'पाणीपुरवठा सूचना', 'शेतकरी योजना', 'गावाचा निधी']
      : ['Status of 0487', 'Water notices', 'Farmer schemes', 'Village budget'];

  return (
    <div className="fixed inset-0 z-50 flex justify-center items-end bg-black/40">
      <div className="w-full max-w-[430px] bg-surface-container rounded-t-xl border-t border-outline flex flex-col max-h-[82vh] shadow-xl">
        <div className="px-4 py-3 border-b border-outline flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-full bg-primary-container text-primary flex items-center justify-center">
              <span className="material-symbols-outlined ms-filled text-[18px]">auto_awesome</span>
            </span>
            <div>
              <div className="text-[15px] font-bold text-on-surface">{t('gramMitra')}</div>
              <div className="text-[11px] text-muted">
                {isGroqEnabled()
                  ? lang === 'mr'
                    ? '⚡ Groq AI Live • मराठी व English सहाय्यक'
                    : '⚡ Groq AI Live • Marathi & English Assistant'
                  : lang === 'mr'
                  ? 'मराठी व English सहाय्यक'
                  : 'Marathi & English Assistant'}
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label={t('close')}
            className="w-9 h-9 rounded-full bg-surface text-on-surface-variant flex items-center justify-center"
          >
            <span className="material-symbols-outlined text-[20px]">close</span>
          </button>
        </div>

        {/* Quick Prompt Chips */}
        <div className="px-4 py-2 flex gap-2 overflow-x-auto no-scrollbar border-b border-outline bg-surface/60">
          {quickChips.map((chip) => (
            <button
              key={chip}
              type="button"
              onClick={() => void sendQuery(chip)}
              className="px-3 py-1 rounded-full bg-primary-container text-primary text-[12px] font-semibold whitespace-nowrap border border-outline"
            >
              {chip}
            </button>
          ))}
        </div>

        {/* Chat History */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {displayedMessages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[85%] rounded-lg px-3.5 py-2.5 text-[13.5px] whitespace-pre-line ${
                  m.role === 'user'
                    ? 'bg-primary text-on-primary'
                    : 'bg-surface border border-outline text-on-surface'
                }`}
              >
                {m.text}
                {m.role === 'bot' && (
                  <button
                    type="button"
                    onClick={() => speakText(m.text, lang)}
                    className="mt-1.5 inline-flex items-center gap-1 text-[11px] text-primary font-semibold block"
                  >
                    <span className="material-symbols-outlined text-[14px]">volume_up</span>
                    {t('listenMarathi')}
                  </button>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="text-[12px] text-muted">{lang === 'mr' ? 'उत्तर शोधत आहे...' : 'Thinking...'}</div>
          )}
        </div>

        {/* Input Row */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void sendQuery(input);
          }}
          className="p-3 border-t border-outline flex items-center gap-2 bg-surface-container"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={lang === 'mr' ? 'मराठी किंवा English मध्ये विचारा...' : 'Ask in Marathi or English...'}
            className="flex-1 rounded-full border-outline bg-surface px-4 py-2 text-[14px] focus:border-primary focus:ring-0"
          />
          {isVoiceInputSupported() && (
            <button
              type="button"
              onClick={() => {
                setListening(true);
                startVoiceInput(
                  lang,
                  (txt) => setInput(txt),
                  () => setListening(false)
                );
              }}
              aria-label="Voice input"
              className={`w-10 h-10 rounded-full flex items-center justify-center ${
                listening ? 'bg-error text-white' : 'bg-surface text-on-surface-variant'
              }`}
            >
              <span className="material-symbols-outlined text-[20px]">mic</span>
            </button>
          )}
          <button
            type="submit"
            className="w-10 h-10 rounded-full bg-primary text-on-primary flex items-center justify-center shrink-0"
          >
            <span className="material-symbols-outlined text-[20px]">send</span>
          </button>
        </form>
      </div>
    </div>
  );
};
