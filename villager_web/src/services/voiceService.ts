import type { LangCode } from '../types/database';

interface SpeechRecognitionLike {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  maxAlternatives: number;
  onresult:
    | ((event: {
        resultIndex: number;
        results: ArrayLike<{ isFinal?: boolean; 0: { transcript: string } }>;
      }) => void)
    | null;
  onerror: ((event: { error?: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

export function isVoiceInputSupported(): boolean {
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export function startVoiceInput(
  lang: LangCode,
  onTranscript: (text: string, isFinal?: boolean) => void,
  onDone?: (errorCode?: string) => void,
  options?: { continuous?: boolean }
): () => void {
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
  if (!Ctor) {
    onDone?.('unsupported');
    return () => undefined;
  }
  const rec = new Ctor();
  rec.lang = lang === 'mr' ? 'mr-IN' : 'en-IN';
  rec.continuous = Boolean(options?.continuous);
  rec.interimResults = true;
  rec.maxAlternatives = 1;

  let finished = false;
  const finish = (err?: string) => {
    if (finished) return;
    finished = true;
    onDone?.(err);
  };

  let finalText = '';
  rec.onresult = (e) => {
    let interim = '';
    for (let i = e.resultIndex || 0; i < e.results.length; i += 1) {
      const seg = e.results[i]?.[0]?.transcript || '';
      if (e.results[i]?.isFinal) {
        finalText = `${finalText} ${seg}`.trim();
      } else {
        interim = `${interim} ${seg}`.trim();
      }
    }
    const combined = `${finalText} ${interim}`.trim();
    if (combined) {
      onTranscript(combined, Boolean(!interim && finalText));
    }
  };
  rec.onerror = (e) => finish(e?.error || 'error');
  rec.onend = () => finish();
  rec.start();

  return () => {
    try {
      rec.stop();
    } catch {
      finish();
    }
  };
}

export function speakText(text: string, lang: LangCode): void {
  if (!('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = lang === 'mr' ? 'mr-IN' : 'en-IN';
  utter.rate = 0.95;
  window.speechSynthesis.speak(utter);
}
