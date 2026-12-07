import type { LangCode } from '../types/database';

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  maxAlternatives: number;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
}

export function isVoiceInputSupported(): boolean {
  const w = window as unknown as Record<string, unknown>;
  return Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export function startVoiceInput(
  lang: LangCode,
  onTranscript: (text: string) => void,
  onDone?: () => void
): void {
  const w = window as unknown as {
    SpeechRecognition?: new () => SpeechRecognitionLike;
    webkitSpeechRecognition?: new () => SpeechRecognitionLike;
  };
  const Ctor = w.SpeechRecognition || w.webkitSpeechRecognition;
  if (!Ctor) {
    onDone?.();
    return;
  }
  const rec = new Ctor();
  rec.lang = lang === 'mr' ? 'mr-IN' : 'en-IN';
  rec.interimResults = false;
  rec.maxAlternatives = 1;
  rec.onresult = (e) => {
    const txt = e.results?.[0]?.[0]?.transcript || '';
    if (txt) onTranscript(txt);
  };
  rec.onerror = () => onDone?.();
  rec.onend = () => onDone?.();
  rec.start();
}

export function speakText(text: string, lang: LangCode): void {
  if (!('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = lang === 'mr' ? 'mr-IN' : 'en-IN';
  utter.rate = 0.95;
  window.speechSynthesis.speak(utter);
}
