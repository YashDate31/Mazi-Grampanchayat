import React, { useEffect, useRef, useState } from 'react';
import { useLanguage } from '../context/LanguageContext';
import { askGramMitra } from '../services/aiService';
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

function renderInlineMarkdown(text: string): React.ReactNode[] {
  const tokens = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return tokens.map((tok, i) => {
    if (tok.startsWith('**') && tok.endsWith('**') && tok.length > 4) {
      return (
        <strong key={i} className="font-bold text-slate-900">
          {tok.slice(2, -2)}
        </strong>
      );
    }
    if (tok.startsWith('`') && tok.endsWith('`') && tok.length > 2) {
      return (
        <code key={i} className="px-1 py-0.5 rounded bg-slate-200/80 text-[12px] font-metric text-slate-900">
          {tok.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={i}>{tok}</React.Fragment>;
  });
}

const FormattedBotMessage: React.FC<{ text: string }> = ({ text }) => {
  const lines = text.replace(/\r\n/g, '\n').split('\n');
  const blocks: React.ReactNode[] = [];
  let bullets: string[] = [];
  let tableRows: string[][] = [];

  const flushBullets = (keyPrefix: string) => {
    if (!bullets.length) return;
    blocks.push(
      <ul key={`${keyPrefix}-ul`} className="list-disc pl-4 space-y-1 my-1">
        {bullets.map((b, idx) => (
          <li key={idx} className="leading-snug">
            {renderInlineMarkdown(b)}
          </li>
        ))}
      </ul>
    );
    bullets = [];
  };

  const flushTable = (keyPrefix: string) => {
    if (!tableRows.length) return;
    blocks.push(
      <div key={`${keyPrefix}-tbl`} className="overflow-x-auto my-1.5 rounded-lg border border-outline">
        <table className="w-full text-[12px] border-collapse">
          <tbody>
            {tableRows.map((row, rIdx) => (
              <tr key={rIdx} className={rIdx === 0 ? 'bg-emerald-50 font-bold' : rIdx % 2 === 1 ? 'bg-white' : 'bg-slate-50'}>
                {row.map((cell, cIdx) => (
                  <td key={cIdx} className="px-2 py-1 border-b border-outline/60 text-left align-top">
                    {renderInlineMarkdown(cell)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
    tableRows = [];
  };

  lines.forEach((raw, idx) => {
    const s = raw.trim();
    if (s.startsWith('|') && s.endsWith('|') && s.length > 2) {
      flushBullets(`b${idx}`);
      const cells = s
        .slice(1, -1)
        .split('|')
        .map((c) => c.trim());
      if (!cells.every((c) => /^:?-{2,}:?$/.test(c || '---'))) {
        tableRows.push(cells);
      }
      return;
    }
    flushTable(`t${idx}`);

    if (!s) {
      flushBullets(`e${idx}`);
      return;
    }

    const hm = s.match(/^#{1,4}\s+(.*)$/);
    if (hm) {
      flushBullets(`h${idx}`);
      blocks.push(
        <div key={`h-${idx}`} className="font-bold text-primary text-[13.5px] mt-1.5 mb-0.5">
          {renderInlineMarkdown(hm[1])}
        </div>
      );
      return;
    }

    const bm = s.match(/^(?:[-*•]|\d+[.)])\s+(.*)$/);
    if (bm) {
      bullets.push(bm[1]);
      return;
    }

    flushBullets(`p${idx}`);
    blocks.push(
      <p key={`p-${idx}`} className="my-1 leading-relaxed">
        {renderInlineMarkdown(s)}
      </p>
    );
  });

  flushTable('tend');
  flushBullets('bend');

  return <div className="space-y-0.5">{blocks}</div>;
};

export const GramMitraDrawer: React.FC<GramMitraDrawerProps> = ({ open, onClose, snapshot }) => {
  const { lang, t } = useLanguage();
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [messages, setMessages] = useState<Message[]>([]);
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages, loading, open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  const welcomeText =
    lang === 'mr'
      ? 'नमस्कार! मी ग्राम मित्र सहाय्यक आहे. तक्रार क्रमांक (उदा. 0487), सरकारी योजना, पाणीपुरवठा सूचना किंवा गावातील विकासकामांबद्दल विचारा.'
      : 'Namaskar! I am Gram Mitra, your village helpdesk assistant. Ask about complaint status (e.g. 0487), welfare schemes, water notices, or village works.';
  const displayedMessages = messages.length ? messages : [{ role: 'bot' as const, text: welcomeText }];

  const sendQuery = async (text: string) => {
    const q = text.trim();
    if (!q || loading) return;
    setInput('');
    const nextHistory = [...messages, { role: 'user' as const, text: q }];
    setMessages(nextHistory);
    setLoading(true);
    try {
      const reply = await askGramMitra(q, lang, snapshot, messages);
      setMessages((prev) => [...prev, { role: 'bot', text: reply }]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: 'bot',
          text:
            lang === 'mr'
              ? 'क्षमस्व, सध्या उत्तर मिळवता आले नाही. कृपया पुन्हा प्रयत्न करा.'
              : 'Sorry, I could not fetch a response right now. Please try again.',
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const quickChips =
    lang === 'mr'
      ? ['तक्रार 0487 स्थिती', 'पाणीपुरवठा सूचना', 'शेतकरी योजना', 'गावाचा निधी']
      : ['Status of 0487', 'Water notices', 'Farmer schemes', 'Village budget'];

  return (
    <div
      className="fixed inset-0 z-50 flex justify-center items-end bg-black/40"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="w-full max-w-[430px] bg-surface-container rounded-t-xl border-t border-outline flex flex-col max-h-[82vh] shadow-xl">
        <div className="px-4 py-3 border-b border-outline flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="w-8 h-8 rounded-full bg-primary-container text-primary flex items-center justify-center">
              <span className="material-symbols-outlined ms-filled text-[18px]">support_agent</span>
            </span>
            <div>
              <div className="text-[15px] font-bold text-on-surface">{t('gramMitra')}</div>
              <div className="text-[11px] text-muted">
                {lang === 'mr' ? 'ग्रामपंचायत मराठी व English सहाय्यक' : 'Village Helpdesk • Marathi & English'}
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
        <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-3">
          {displayedMessages.map((m, idx) => (
            <div key={idx} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div
                className={`max-w-[88%] rounded-xl px-3.5 py-2.5 text-[13.5px] ${
                  m.role === 'user'
                    ? 'bg-primary text-on-primary whitespace-pre-line shadow-xs'
                    : 'bg-surface border border-outline text-on-surface shadow-xs'
                }`}
              >
                {m.role === 'user' ? m.text : <FormattedBotMessage text={m.text} />}
                {m.role === 'bot' && (
                  <button
                    type="button"
                    onClick={() => speakText(m.text, lang)}
                    className="mt-1.5 inline-flex items-center gap-1 text-[11px] text-primary font-semibold"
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
