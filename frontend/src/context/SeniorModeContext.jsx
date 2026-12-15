import { createContext, useCallback, useContext, useEffect, useState } from "react";

const SeniorModeContext = createContext(null);
const STORAGE_KEY = "medicare_accessibility";

function load() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY)) || {};
  } catch {
    return {};
  }
}

/**
 * Accessibility preferences for elderly users:
 * - seniorMode: larger text, bigger tap targets, higher contrast
 * - voiceReplies: AI answers are read aloud
 * - speechLang: language the microphone listens in (hi-IN / en-IN)
 */
export function SeniorModeProvider({ children }) {
  const saved = load();
  const [seniorMode, setSeniorMode] = useState(Boolean(saved.seniorMode));
  const [voiceReplies, setVoiceReplies] = useState(saved.voiceReplies ?? true);
  const [speechLang, setSpeechLang] = useState(saved.speechLang || "hi-IN");

  useEffect(() => {
    document.documentElement.classList.toggle("senior", seniorMode);
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ seniorMode, voiceReplies, speechLang }));
  }, [seniorMode, voiceReplies, speechLang]);

  const toggleSeniorMode = useCallback(() => setSeniorMode((v) => !v), []);
  const toggleVoiceReplies = useCallback(() => setVoiceReplies((v) => !v), []);

  return (
    <SeniorModeContext.Provider
      value={{ seniorMode, toggleSeniorMode, voiceReplies, toggleVoiceReplies, speechLang, setSpeechLang }}
    >
      {children}
    </SeniorModeContext.Provider>
  );
}

export function useSeniorMode() {
  const ctx = useContext(SeniorModeContext);
  if (!ctx) throw new Error("useSeniorMode must be used within SeniorModeProvider");
  return ctx;
}
