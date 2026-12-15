import { useCallback, useEffect, useRef, useState } from "react";

/**
 * Browser speech: speech-to-text (Web Speech API) and text-to-speech (speechSynthesis).
 * Works in Chrome / Edge / Android Chrome / Safari. Hindi uses hi-IN, English uses en-IN.
 */

const Recognition =
  typeof window !== "undefined" ? window.SpeechRecognition || window.webkitSpeechRecognition : null;

export const speechSupport = {
  listen: Boolean(Recognition),
  speak: typeof window !== "undefined" && "speechSynthesis" in window,
};

const DEVANAGARI = /[ऀ-ॿ]/;

function cleanForSpeech(text) {
  return String(text || "")
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/\{[^{}]*"suggested_specialties"[^{}]*\}/g, " ")
    .replace(/[*#_`>~]/g, " ")
    .replace(/https?:\/\/\S+/g, " ")
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function pickVoice(lang) {
  const voices = window.speechSynthesis?.getVoices?.() || [];
  const base = lang.split("-")[0];
  return (
    voices.find((v) => v.lang === lang && /female|google|neerja|swara|heera|kalpana/i.test(v.name)) ||
    voices.find((v) => v.lang === lang) ||
    voices.find((v) => v.lang?.startsWith(base)) ||
    null
  );
}

/** Speak text aloud; splits into sentences (Chrome cuts long utterances). Returns a cancel fn. */
export function speakText(text, { rate = 0.92, onEnd, lang } = {}) {
  if (!speechSupport.speak) {
    onEnd?.();
    return () => {};
  }
  const clean = cleanForSpeech(text);
  const synth = window.speechSynthesis;
  synth.cancel();
  if (!clean) {
    onEnd?.();
    return () => {};
  }
  const voiceLang = lang || (DEVANAGARI.test(clean) ? "hi-IN" : "en-IN");
  const chunks = clean.match(/[^.!?।]+[.!?।]?/g)?.map((c) => c.trim()).filter(Boolean) || [clean];
  const voice = pickVoice(voiceLang);
  chunks.forEach((chunk, i) => {
    const u = new SpeechSynthesisUtterance(chunk);
    u.lang = voiceLang;
    if (voice) u.voice = voice;
    u.rate = rate;
    u.pitch = 1;
    if (i === chunks.length - 1) {
      u.onend = () => onEnd?.();
      u.onerror = () => onEnd?.();
    }
    synth.speak(u);
  });
  return () => synth.cancel();
}

export function stopSpeaking() {
  if (speechSupport.speak) window.speechSynthesis.cancel();
}

/**
 * useSpeechRecognition — tap to talk. Calls onResult(finalText) when the person stops speaking.
 */
export function useSpeechRecognition({ lang = "hi-IN", onResult } = {}) {
  const [listening, setListening] = useState(false);
  const [interim, setInterim] = useState("");
  const [error, setError] = useState("");
  const recRef = useRef(null);
  const onResultRef = useRef(onResult);
  onResultRef.current = onResult;

  useEffect(() => {
    // Load voices early (Chrome populates them asynchronously)
    if (speechSupport.speak) window.speechSynthesis.getVoices();
    return () => recRef.current?.abort?.();
  }, []);

  const stop = useCallback(() => {
    recRef.current?.stop?.();
  }, []);

  const start = useCallback(() => {
    if (!Recognition) {
      setError("Voice input isn't supported in this browser. Please use Chrome or Edge.");
      return;
    }
    stopSpeaking();
    recRef.current?.abort?.();
    const rec = new Recognition();
    rec.lang = lang;
    rec.interimResults = true;
    rec.continuous = false;
    rec.maxAlternatives = 1;
    let finalText = "";

    rec.onstart = () => {
      setError("");
      setInterim("");
      setListening(true);
    };
    rec.onresult = (event) => {
      let live = "";
      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const res = event.results[i];
        if (res.isFinal) finalText += res[0].transcript;
        else live += res[0].transcript;
      }
      setInterim((finalText + " " + live).trim());
    };
    rec.onerror = (event) => {
      if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        setError("Microphone permission denied. Please allow the mic in your browser settings.");
      } else if (event.error === "no-speech") {
        setError("I didn't hear anything. Please tap the mic and speak again.");
      } else if (event.error !== "aborted") {
        setError("Voice input stopped. Please try again.");
      }
    };
    rec.onend = () => {
      setListening(false);
      setInterim("");
      const text = finalText.trim();
      if (text) onResultRef.current?.(text);
    };
    recRef.current = rec;
    try {
      rec.start();
    } catch {
      setListening(false);
    }
  }, [lang]);

  const toggle = useCallback(() => (listening ? stop() : start()), [listening, start, stop]);

  return { supported: speechSupport.listen, listening, interim, error, start, stop, toggle };
}
