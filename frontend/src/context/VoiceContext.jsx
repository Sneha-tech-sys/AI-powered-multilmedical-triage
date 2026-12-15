import { createContext, useCallback, useContext, useEffect, useState } from "react";

const VoiceContext = createContext(null);
const STORAGE_KEY = "medicare_voice";

function load() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {};
  } catch {
    return {};
  }
}

/**
 * Voice preferences for the AI chat:
 * - voiceReplies: AI answers are read aloud
 * - speechLang: language the microphone listens in (hi-IN / en-IN)
 */
export function VoiceProvider({ children }) {
  const saved = load();
  const [voiceReplies, setVoiceReplies] = useState(saved.voiceReplies ?? true);
  const [speechLang, setSpeechLang] = useState(saved.speechLang || "hi-IN");

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ voiceReplies, speechLang }));
  }, [voiceReplies, speechLang]);

  const toggleVoiceReplies = useCallback(() => setVoiceReplies((v) => !v), []);

  return (
    <VoiceContext.Provider value={{ voiceReplies, toggleVoiceReplies, speechLang, setSpeechLang }}>
      {children}
    </VoiceContext.Provider>
  );
}

export function useVoice() {
  const ctx = useContext(VoiceContext);
  if (!ctx) throw new Error("useVoice must be used within VoiceProvider");
  return ctx;
}
