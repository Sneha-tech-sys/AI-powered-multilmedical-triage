import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { AlertTriangle, Headphones, RotateCcw, Send, ShieldAlert, User, Volume2, VolumeX } from "lucide-react";
import { useChat } from "../context/ChatContext";
import { useVoice } from "../context/VoiceContext";
import { speakText, speechSupport, stopSpeaking, useSpeechRecognition } from "../hooks/useSpeech";
import MicButton from "../components/MicButton";
import AiGirlAvatar from "../components/AiGirlAvatar";
import NearbyCare from "../components/NearbyCare";

const LANGUAGES = [
  { key: "Auto", label: "Auto (Any Language)" },
  { key: "English", label: "English" },
  { key: "Hindi", label: "हिंदी" },
  { key: "Hinglish", label: "Hinglish" },
];

export default function Chat() {
  const location = useLocation();
  const {
    language,
    changeLanguage,
    messages,
    sending,
    prefilledPrompt,
    setPrefilledPrompt,
    hasEmergency,
    sendMessage,
    startNewChat,
  } = useChat();

  const [input, setInput] = useState("");
  const [handsFree, setHandsFree] = useState(false);
  const [speakingId, setSpeakingId] = useState(null);
  const inputRef = useRef(null);
  const bottomRef = useRef(null);
  const lastSpokenRef = useRef(null);
  const { voiceReplies, toggleVoiceReplies, speechLang, setSpeechLang } = useVoice();

  const speech = useSpeechRecognition({
    lang: speechLang,
    onResult: (text) => {
      setInput("");
      sendMessage(text);
    },
  });

  // Mark existing history as already spoken so only new replies are read aloud
  useEffect(() => {
    const last = messages[messages.length - 1];
    lastSpokenRef.current = last?.id ?? null;
    return () => stopSpeaking();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const speakMessage = (msg, thenListen = false) => {
    setSpeakingId(msg.id);
    speakText(msg.content, {
      onEnd: () => {
        setSpeakingId((cur) => (cur === msg.id ? null : cur));
        if (thenListen) speech.start();
      },
    });
  };

  // Read new AI replies aloud; in hands-free mode, listen again afterwards
  useEffect(() => {
    const last = messages[messages.length - 1];
    if (!last || last.role !== "assistant" || last.id === lastSpokenRef.current) return;
    lastSpokenRef.current = last.id;
    if (voiceReplies || handsFree) speakMessage(last, handsFree && last.urgency !== "high");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [messages]);

  const toggleHandsFree = () => {
    if (handsFree) {
      setHandsFree(false);
      speech.stop();
      stopSpeaking();
    } else {
      setHandsFree(true);
      speech.start();
    }
  };

  // Landing page questions arrive as autoSend and go straight to the assistant (once per navigation).
  const autoSentRef = useRef(null);
  useEffect(() => {
    const auto = location.state?.autoSend;
    if (auto && autoSentRef.current !== location.key) {
      autoSentRef.current = location.key;
      sendMessage(auto);
      window.history.replaceState({}, "");
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [location.key]);

  // Only the latest AI suggestion gets the nearby-care panel, so the thread stays readable.
  const nearbyForId = [...messages].reverse().find((m) => m.role === "assistant" && m.suggested_specialties?.length)?.id;

  useEffect(() => {
    const incoming = location.state?.prefilledPrompt || prefilledPrompt;
    if (incoming) {
      setInput(incoming);
      setPrefilledPrompt("");
      inputRef.current?.focus();
    }
  }, [location.state, prefilledPrompt, setPrefilledPrompt]);

  useEffect(() => {
    // Scroll only the message list, never the whole page
    const list = bottomRef.current?.closest(".overflow-y-auto");
    list?.scrollTo({ top: list.scrollHeight, behavior: "smooth" });
  }, [messages, sending]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!input.trim() || sending) return;
    const text = input;
    setInput("");
    await sendMessage(text);
  };

  return (
    <div className="mesh-bg min-h-full">
    <div className="max-w-5xl mx-auto px-2.5 sm:px-6 lg:px-8 py-3 sm:py-8">
      <div className="glass bg-white/80 rounded-3xl overflow-hidden flex flex-col h-[calc(100dvh-11.5rem)] sm:h-[78vh] min-h-[420px] sm:min-h-[540px]">
        {/* Header Bar */}
        <div className="px-3.5 sm:px-5 py-3 sm:py-4 border-b border-slate-200/70 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 sm:gap-3 bg-white/60">
          <div className="flex items-center gap-2.5 sm:gap-3">
            <AiGirlAvatar className="w-10 h-10 sm:w-12 sm:h-12 shrink-0" wave />
            <div className="min-w-0">
              <h1 className="font-heading text-base sm:text-lg font-semibold text-slate-900 leading-tight">
                AI Medical Triage Assistant
              </h1>
              <p className="text-[11px] sm:text-xs text-slate-500">
                Hey! How can I help? Chat in any language &amp; get verified specialist matches
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center rounded-full border border-slate-200 p-0.5 bg-brand-50 overflow-x-auto max-w-full">
              {LANGUAGES.map((lang) => (
                <button
                  key={lang.key}
                  type="button"
                  onClick={() => changeLanguage(lang.key)}
                  className={`whitespace-nowrap px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-full text-[11px] sm:text-xs font-medium transition-colors duration-200 ${
                    language === lang.key
                      ? "bg-brand-600 text-white shadow-sm"
                      : "text-slate-600 hover:text-brand-600"
                  }`}
                >
                  {lang.key === "Auto" ? (
                    <>
                      Auto<span className="hidden sm:inline"> (Any Language)</span>
                    </>
                  ) : (
                    lang.label
                  )}
                </button>
              ))}
            </div>
            <select
              value={speechLang}
              onChange={(e) => setSpeechLang(e.target.value)}
              aria-label="Language the microphone listens in"
              className="px-2.5 py-1 sm:py-1.5 rounded-full border border-slate-200 text-[11px] sm:text-xs font-medium text-slate-700 bg-white"
            >
              <option value="hi-IN">🎙 हिंदी / Hinglish</option>
              <option value="en-IN">🎙 English</option>
            </select>
            {speechSupport.speak && (
              <button
                type="button"
                onClick={() => {
                  if (voiceReplies) stopSpeaking();
                  toggleVoiceReplies();
                }}
                aria-pressed={voiceReplies}
                className={`whitespace-nowrap inline-flex items-center gap-1.5 px-3 py-1 sm:py-1.5 rounded-full border text-[11px] sm:text-xs font-medium transition-colors ${
                  voiceReplies
                    ? "border-brand-600 bg-brand-50 text-brand-700"
                    : "border-slate-200 text-slate-700 hover:border-brand-600"
                }`}
              >
                {voiceReplies ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
                {voiceReplies ? "Voice on" : "Voice off"}
              </button>
            )}
            <button
              type="button"
              onClick={startNewChat}
              className="whitespace-nowrap inline-flex items-center gap-1.5 px-3 py-1 sm:py-1.5 rounded-full border border-slate-200 text-[11px] sm:text-xs font-medium text-slate-700 hover:border-brand-600 hover:text-brand-600 transition-colors"
            >
              <RotateCcw className="w-3.5 h-3.5" />
              New Chat
            </button>
          </div>
        </div>

        {/* High Urgency Red Banner */}
        {hasEmergency && (
          <div
            role="alert"
            className="bg-[#DC2626] text-white px-5 py-3 flex items-center gap-3 text-sm font-semibold"
          >
            <AlertTriangle className="w-5 h-5 shrink-0" />
            <span>⚠️ This may be an emergency. Please call 108 immediately.</span>
          </div>
        )}

        {/* Messages Feed */}
        <div className="flex-1 overflow-y-auto p-3.5 sm:p-5 space-y-4 sm:space-y-5 bg-gradient-to-b from-ink-50/60 to-white/40">
          {messages.map((msg) => (
            <div key={msg.id} className="space-y-3">
              <div
                className={`flex items-start gap-3 ${
                  msg.role === "user" ? "justify-end" : "justify-start"
                }`}
              >
                {msg.role === "assistant" && (
                  <AiGirlAvatar className="w-9 h-9 shrink-0 mt-0.5" wave={false} />
                )}

                <div
                  className={`max-w-[82%] sm:max-w-[75%] rounded-2xl px-4 py-3 text-sm leading-relaxed whitespace-pre-line ${
                    msg.role === "user"
                      ? "bg-gradient-to-br from-brand-600 to-brand-500 text-white rounded-br-md shadow-glow animate-fade-up"
                      : "bg-white border border-slate-200/80 text-slate-800 rounded-bl-md shadow-soft animate-fade-up"
                  }`}
                >
                  {msg.content}

                  {msg.role === "assistant" && speechSupport.speak && (
                    <button
                      type="button"
                      onClick={() => (speakingId === msg.id ? (stopSpeaking(), setSpeakingId(null)) : speakMessage(msg))}
                      className="mt-2 flex items-center gap-1 text-[11px] font-semibold text-brand-600 hover:text-brand-800"
                      aria-label={speakingId === msg.id ? "Stop reading aloud" : "Read this reply aloud"}
                    >
                      {speakingId === msg.id ? <VolumeX className="w-3.5 h-3.5" /> : <Volume2 className="w-3.5 h-3.5" />}
                      {speakingId === msg.id ? "Stop" : "Listen"}
                    </button>
                  )}

                  {msg.role === "assistant" &&
                    msg.suggested_specialties &&
                    msg.suggested_specialties.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-slate-200 flex flex-wrap items-center gap-1.5">
                        <span className="text-[11px] font-medium text-slate-500">
                          Suggested Specialties:
                        </span>
                        {msg.suggested_specialties.map((spec) => (
                          <span
                            key={spec}
                            className="px-2.5 py-0.5 rounded-full bg-brand-50 border border-slate-200 text-brand-600 text-xs font-medium"
                          >
                            {spec}
                          </span>
                        ))}
                      </div>
                    )}

                  {msg.role === "assistant" && msg.sources && msg.sources.length > 0 && (
                    <details className="mt-2.5 pt-2 border-t border-slate-200 text-xs">
                      <summary className="cursor-pointer font-medium text-brand-600 select-none">
                        📚 Sources ({msg.sources.length})
                      </summary>
                      <ul className="mt-2 space-y-1.5 text-slate-600">
                        {msg.sources.map((src, idx) => (
                          <li key={idx} className="bg-brand-50 rounded-lg p-2 border border-slate-200">
                            <span className="font-semibold text-slate-800">{src.source}: </span>
                            <span>{src.snippet}</span>
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </div>

                {msg.role === "user" && (
                  <div className="w-8 h-8 rounded-full bg-brand-100 text-brand-600 flex items-center justify-center shrink-0 mt-0.5">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>

              {msg.id === nearbyForId && (
                <div className="pl-11 max-w-3xl">
                  <NearbyCare
                    specialty={msg.suggested_specialties[0]}
                    initialDoctors={msg.suggested_doctors || []}
                  />
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="flex items-start gap-3">
              <AiGirlAvatar className="w-9 h-9 shrink-0" wave={false} />
              <div className="bg-white border border-slate-200 rounded-2xl px-4 py-3 shadow-sm flex items-center gap-1.5">
                <span className="w-2 h-2 bg-brand-600 rounded-full animate-bounce" />
                <span className="w-2 h-2 bg-brand-600 rounded-full animate-bounce [animation-delay:150ms]" />
                <span className="w-2 h-2 bg-brand-600 rounded-full animate-bounce [animation-delay:300ms]" />
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Disclaimer + Input Bar */}
        <div className="bg-white border-t border-slate-200 p-3 sm:p-4 space-y-2">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
            <ShieldAlert className="w-3.5 h-3.5 text-brand-600 shrink-0" />
            <span>
              Triage guidance only — not a medical diagnosis. Always consult a licensed physician.
            </span>
          </div>
          {(speech.listening || speech.error || handsFree) && (
            <div
              role="status"
              aria-live="polite"
              className={`text-xs sm:text-sm rounded-xl px-3 py-2 ${
                speech.error ? "bg-amber-50 text-amber-800" : "bg-red-50 text-red-700"
              }`}
            >
              {speech.error
                ? speech.error
                : speech.listening
                ? `🎙 Sun rahi hoon… ${speech.interim || "boliye"}`
                : speakingId
                ? "🔊 Jawab bol rahi hoon… (hands-free mode on)"
                : sending
                ? "⏳ Soch rahi hoon…"
                : "Hands-free mode on — tap the headphones to stop."}
            </div>
          )}
          <form onSubmit={handleSubmit} className="flex items-center gap-2 sm:gap-2.5">
            <MicButton
              listening={speech.listening}
              supported={speech.supported}
              onClick={speech.toggle}
              disabled={sending}
            />
            {speech.supported && (
              <button
                type="button"
                onClick={toggleHandsFree}
                aria-pressed={handsFree}
                title="Hands-free conversation: speak, listen to the reply, speak again"
                aria-label="Hands-free conversation mode"
                className={`hidden sm:inline-flex shrink-0 w-11 h-11 sm:w-12 sm:h-12 items-center justify-center rounded-full border transition-colors ${
                  handsFree ? "bg-ink-900 border-ink-900 text-white" : "border-slate-200 text-slate-600 hover:border-brand-600"
                }`}
              >
                <Headphones className="w-5 h-5" />
              </button>
            )}
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type, or tap the mic and speak…"
              className="flex-1 min-w-0 px-3.5 sm:px-4 py-2 sm:py-2.5 rounded-full border border-slate-200 text-sm focus:outline-none focus:border-brand-600"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              className="shrink-0 inline-flex items-center gap-1.5 sm:gap-2 px-4 sm:px-6 py-2 sm:py-2.5 rounded-full bg-gradient-to-r from-brand-600 to-brand-500 text-white text-sm font-semibold shadow-glow hover:from-brand-700 hover:to-brand-600 disabled:opacity-50 disabled:shadow-none transition-all duration-200"
            >
              <span>Send</span>
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
    </div>
  );
}
