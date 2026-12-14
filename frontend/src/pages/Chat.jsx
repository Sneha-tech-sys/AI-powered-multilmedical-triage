import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";
import { AlertTriangle, RotateCcw, Send, ShieldAlert, User } from "lucide-react";
import { useChat } from "../context/ChatContext";
import AiGirlAvatar from "../components/AiGirlAvatar";
import DoctorCard from "../components/DoctorCard";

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
  const inputRef = useRef(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    const incoming = location.state?.prefilledPrompt || prefilledPrompt;
    if (incoming) {
      setInput(incoming);
      setPrefilledPrompt("");
      inputRef.current?.focus();
    }
  }, [location.state, prefilledPrompt, setPrefilledPrompt]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!input.trim() || sending) return;
    const text = input;
    setInput("");
    await sendMessage(text);
  };

  return (
    <div className="max-w-5xl mx-auto px-2.5 sm:px-6 lg:px-8 py-3 sm:py-8">
      <div className="bg-white border border-rose-100 rounded-2xl shadow-sm overflow-hidden flex flex-col h-[calc(100dvh-11.5rem)] sm:h-[78vh] min-h-[420px] sm:min-h-[540px]">
        {/* Header Bar */}
        <div className="px-3.5 sm:px-5 py-3 sm:py-4 border-b border-rose-100 flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 sm:gap-3 bg-white">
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
            <div className="inline-flex items-center rounded-full border border-rose-200 p-0.5 bg-[#FFF5F8] overflow-x-auto max-w-full">
              {LANGUAGES.map((lang) => (
                <button
                  key={lang.key}
                  type="button"
                  onClick={() => changeLanguage(lang.key)}
                  className={`whitespace-nowrap px-2.5 sm:px-3 py-1 sm:py-1.5 rounded-full text-[11px] sm:text-xs font-medium transition-colors duration-200 ${
                    language === lang.key
                      ? "bg-[#E11D6C] text-white shadow-sm"
                      : "text-slate-600 hover:text-[#E11D6C]"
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
            <button
              type="button"
              onClick={startNewChat}
              className="whitespace-nowrap inline-flex items-center gap-1.5 px-3 py-1 sm:py-1.5 rounded-full border border-rose-200 text-[11px] sm:text-xs font-medium text-slate-700 hover:border-[#E11D6C] hover:text-[#E11D6C] transition-colors"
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
        <div className="flex-1 overflow-y-auto p-3.5 sm:p-5 space-y-4 sm:space-y-5 bg-[#FFF9FB]">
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
                      ? "bg-[#E11D6C] text-white rounded-br-sm shadow-sm"
                      : "bg-white border border-rose-100 text-slate-800 rounded-bl-sm shadow-sm"
                  }`}
                >
                  {msg.content}

                  {msg.role === "assistant" &&
                    msg.suggested_specialties &&
                    msg.suggested_specialties.length > 0 && (
                      <div className="mt-3 pt-2.5 border-t border-rose-100 flex flex-wrap items-center gap-1.5">
                        <span className="text-[11px] font-medium text-slate-500">
                          Suggested Specialties:
                        </span>
                        {msg.suggested_specialties.map((spec) => (
                          <span
                            key={spec}
                            className="px-2.5 py-0.5 rounded-full bg-[#FDF2F6] border border-rose-200 text-[#E11D6C] text-xs font-medium"
                          >
                            {spec}
                          </span>
                        ))}
                      </div>
                    )}

                  {msg.role === "assistant" && msg.sources && msg.sources.length > 0 && (
                    <details className="mt-2.5 pt-2 border-t border-rose-100 text-xs">
                      <summary className="cursor-pointer font-medium text-[#E11D6C] select-none">
                        📚 Sources ({msg.sources.length})
                      </summary>
                      <ul className="mt-2 space-y-1.5 text-slate-600">
                        {msg.sources.map((src, idx) => (
                          <li key={idx} className="bg-[#FFF5F8] rounded-lg p-2 border border-rose-100">
                            <span className="font-semibold text-slate-800">{src.source}: </span>
                            <span>{src.snippet}</span>
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </div>

                {msg.role === "user" && (
                  <div className="w-8 h-8 rounded-full bg-rose-100 text-[#E11D6C] flex items-center justify-center shrink-0 mt-0.5">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>

              {/* Suggested Doctors Mini Cards */}
              {msg.role === "assistant" &&
                msg.suggested_doctors &&
                msg.suggested_doctors.length > 0 && (
                  <div className="pl-11 space-y-2 max-w-3xl">
                    <p className="text-xs font-semibold text-slate-600">
                      Top Verified Doctors for Your Symptoms:
                    </p>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                      {msg.suggested_doctors.map((doc) => (
                        <DoctorCard key={doc.id} doctor={doc} variant="mini" />
                      ))}
                    </div>
                  </div>
                )}
            </div>
          ))}

          {sending && (
            <div className="flex items-start gap-3">
              <AiGirlAvatar className="w-9 h-9 shrink-0" wave={false} />
              <div className="bg-white border border-rose-100 rounded-2xl px-4 py-3 shadow-sm flex items-center gap-1.5">
                <span className="w-2 h-2 bg-[#E11D6C] rounded-full animate-bounce" />
                <span className="w-2 h-2 bg-[#E11D6C] rounded-full animate-bounce [animation-delay:150ms]" />
                <span className="w-2 h-2 bg-[#E11D6C] rounded-full animate-bounce [animation-delay:300ms]" />
              </div>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Disclaimer + Input Bar */}
        <div className="bg-white border-t border-rose-100 p-3 sm:p-4 space-y-2">
          <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
            <ShieldAlert className="w-3.5 h-3.5 text-[#E11D6C] shrink-0" />
            <span>
              Triage guidance only — not a medical diagnosis. Always consult a licensed physician.
            </span>
          </div>
          <form onSubmit={handleSubmit} className="flex items-center gap-2 sm:gap-2.5">
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Describe your symptoms in any language..."
              className="flex-1 min-w-0 px-3.5 sm:px-4 py-2 sm:py-2.5 rounded-full border border-rose-200 text-sm focus:outline-none focus:border-[#E11D6C]"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              className="shrink-0 inline-flex items-center gap-1.5 sm:gap-2 px-4 sm:px-6 py-2 sm:py-2.5 rounded-full bg-[#E11D6C] text-white text-sm font-medium hover:bg-[#BE185D] disabled:opacity-50 transition-colors duration-200"
            >
              <span>Send</span>
              <Send className="w-4 h-4" />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
