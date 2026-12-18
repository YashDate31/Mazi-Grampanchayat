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

export function isWhisperRecordingSupported(): boolean {
  return Boolean(
    typeof navigator !== 'undefined' &&
      navigator.mediaDevices &&
      typeof navigator.mediaDevices.getUserMedia === 'function' &&
      typeof MediaRecorder !== 'undefined'
  );
}

export function isVoiceInputSupported(): boolean {
  const w = window as unknown as Record<string, unknown>;
  return isWhisperRecordingSupported() || Boolean(w.SpeechRecognition || w.webkitSpeechRecognition);
}

export function startAudioRecording(
  onAudioReady: (audioB64: string, mimeType: string) => void,
  onError: (errorCode: string) => void
): () => void {
  let recorder: MediaRecorder | null = null;
  let stream: MediaStream | null = null;
  let cancelled = false;
  const chunks: BlobPart[] = [];

  const stopTracks = () => {
    stream?.getTracks().forEach((tr) => {
      try {
        tr.stop();
      } catch {
        // ignore track stop error
      }
    });
  };

  navigator.mediaDevices
    .getUserMedia({ audio: true })
    .then((mediaStream) => {
      if (cancelled) {
        mediaStream.getTracks().forEach((tr) => tr.stop());
        return;
      }
      stream = mediaStream;
      const preferred = MediaRecorder.isTypeSupported?.('audio/webm;codecs=opus')
        ? 'audio/webm;codecs=opus'
        : MediaRecorder.isTypeSupported?.('audio/webm')
          ? 'audio/webm'
          : '';
      recorder = preferred ? new MediaRecorder(mediaStream, { mimeType: preferred }) : new MediaRecorder(mediaStream);
      recorder.ondataavailable = (ev) => {
        if (ev.data && ev.data.size > 0) chunks.push(ev.data);
      };
      recorder.onstop = () => {
        stopTracks();
        const mime = recorder?.mimeType || preferred || 'audio/webm';
        const blob = new Blob(chunks, { type: mime });
        if (!blob.size) {
          onError('empty-audio');
          return;
        }
        const reader = new FileReader();
        reader.onloadend = () => {
          const res = typeof reader.result === 'string' ? reader.result : '';
          const b64 = res.includes(',') ? res.split(',')[1] : res;
          if (b64) {
            onAudioReady(b64, mime);
          } else {
            onError('encode-failed');
          }
        };
        reader.onerror = () => onError('encode-failed');
        reader.readAsDataURL(blob);
      };
      recorder.onerror = () => {
        stopTracks();
        onError('recorder-error');
      };
      recorder.start();
    })
    .catch((err: unknown) => {
      stopTracks();
      const name = (err as { name?: string })?.name || '';
      onError(name === 'NotAllowedError' || name === 'PermissionDeniedError' ? 'not-allowed' : 'mic-error');
    });

  return () => {
    cancelled = true;
    if (recorder && recorder.state !== 'inactive') {
      try {
        recorder.stop();
      } catch {
        stopTracks();
      }
    } else {
      stopTracks();
    }
  };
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
