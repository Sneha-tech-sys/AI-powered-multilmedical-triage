import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { AlertTriangle, Maximize2, RotateCcw, Send, X } from "lucide-react";
import { useChat } from "../context/ChatContext";
import AiGirlAvatar from "./AiGirlAvatar";
import DoctorCard from "./DoctorCard";

const LANGUAGES = [
  { key: "Auto", label: "Auto (Any)" },
  { key: "English", label: "English" },
  { key: "Hindi", label: "हिंदी" },
  { key: "Hinglish", label: "Hinglish" },
];

export default function ChatWidget() {
  const location = useLocation();
  const {
    language,
    changeLanguage,
    messages,
    sending,
    widgetOpen,
    setWidgetOpen,
    hasEmergency,
    sendMessage,
    startNewChat,
  } = useChat();
  const [input, setInput] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    if (widgetOpen) {
      endRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, sending, widgetOpen]);

  // Hide floating widget on the dedicated /chat page
  if (location.pathname === "/chat") {
    return null;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!input.trim() || sending) return;
    const text = input;
    setInput("");
    await sendMessage(text);
  };

  return (
    <div className="fixed bottom-20 right-4 lg:bottom-5 lg:right-5 z-40">
      {!widgetOpen ? (
        <div className="flex items-end gap-2.5">
          {/* Speech Bubble on Desktop only; mobile/tablet shows only the AI chat button */}
          <button
            type="button"
            onClick={() => setWidgetOpen(true)}
            className="hidden lg:block mb-3 bg-white border border-rose-200 rounded-2xl rounded-br-sm px-4 py-2.5 shadow-lg hover:shadow-xl hover:border-[#E11D6C] transition-all duration-200 text-left animate-ai-float"
          >
            <p className="font-heading font-semibold text-xs text-slate-900">
              Hey! <span className="text-[#E11D6C]">How can I help?</span>
            </p>
            <p className="text-[10px] text-slate-500 mt-0.5">
              Chat with AI in any language
            </p>
          </button>

          {/* Animated Waving SVG AI Girl Button */}
          <button
            type="button"
            onClick={() => setWidgetOpen(true)}
            aria-label="Open MediCare AI Chat Assistant"
            className="group relative flex items-center justify-center rounded-full bg-white p-1 border-2 border-[#E11D6C] shadow-xl hover:scale-105 transition-transform duration-200"
          >
            <AiGirlAvatar className="w-14 h-14 lg:w-16 lg:h-16" wave />
            <span className="absolute -bottom-0.5 right-0 w-3.5 h-3.5 lg:w-4 lg:h-4 rounded-full bg-emerald-500 border-2 border-white" />
          </button>
        </div>
      ) : (
        <section
          aria-label="MediCare AI Quick Chat"
          className="w-[calc(100vw-2rem)] sm:w-[390px] h-[68vh] max-h-[540px] bg-white border border-rose-200 rounded-2xl shadow-2xl flex flex-col overflow-hidden"
        >
          {/* Header */}
          <div className="bg-gradient-to-r from-[#C8165D] via-[#E11D6C] to-[#DB2777] text-white px-4 py-3 flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="bg-white rounded-full p-0.5 shrink-0">
                <AiGirlAvatar className="w-9 h-9" wave />
              </div>
              <div>
                <h3 className="font-heading font-semibold text-sm text-white">
                  MediCare AI Assistant
                </h3>
                <p className="text-[11px] text-rose-100">
                  Replies in your language &bull; 24/7
                </p>
              </div>
            </div>
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={startNewChat}
                title="Reset conversation"
                aria-label="Reset conversation"
                className="p-1.5 rounded-full hover:bg-white/15 transition-colors"
              >
                <RotateCcw className="w-4 h-4" />
              </button>
              <Link
                to="/chat"
                onClick={() => setWidgetOpen(false)}
                title="Open full chat page"
                aria-label="Open full chat page"
                className="p-1.5 rounded-full hover:bg-white/15 transition-colors"
              >
                <Maximize2 className="w-4 h-4" />
              </Link>
              <button
                type="button"
                onClick={() => setWidgetOpen(false)}
                aria-label="Close chat widget"
                className="p-1.5 rounded-full hover:bg-white/15 transition-colors"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Language Toggle */}
          <div className="px-3 py-2 bg-[#FFF5F8] border-b border-rose-100 flex items-center gap-1.5 overflow-x-auto">
            {LANGUAGES.map((lang) => (
              <button
                key={lang.key}
                type="button"
                onClick={() => changeLanguage(lang.key)}
                className={`px-2.5 py-1 rounded-full text-xs font-medium whitespace-nowrap transition-colors duration-200 ${
                  language === lang.key
                    ? "bg-[#E11D6C] text-white"
                    : "bg-white border border-rose-200 text-slate-600 hover:border-[#E11D6C] hover:text-[#E11D6C]"
                }`}
              >
                {lang.label}
              </button>
            ))}
          </div>

          {/* Emergency Red Banner */}
          {hasEmergency && (
            <div className="bg-[#DC2626] text-white px-3 py-2 text-xs font-medium flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>⚠️ This may be an emergency. Please call 108 immediately.</span>
            </div>
          )}

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-3 space-y-3 bg-[#FFF9FB]">
            {messages.map((msg) => (
              <div key={msg.id} className="space-y-2">
                <div
                  className={`flex items-end gap-2 ${
                    msg.role === "user" ? "justify-end" : "justify-start"
                  }`}
                >
                  {msg.role === "assistant" && (
                    <AiGirlAvatar className="w-7 h-7 shrink-0" wave={false} />
                  )}
                  <div
                    className={`max-w-[82%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed whitespace-pre-line ${
                      msg.role === "user"
                        ? "bg-[#E11D6C] text-white rounded-br-sm shadow-sm"
                        : "bg-white border border-rose-100 text-slate-800 rounded-bl-sm shadow-sm"
                    }`}
                  >
                    {msg.content}
                    {msg.role === "assistant" && msg.sources && msg.sources.length > 0 && (
                      <details className="mt-2 pt-1.5 border-t border-rose-100 text-[11px]">
                        <summary className="cursor-pointer font-medium text-[#E11D6C] select-none">
                          📚 Sources ({msg.sources.length})
                        </summary>
                        <ul className="mt-1.5 space-y-1 text-slate-600">
                          {msg.sources.map((src, idx) => (
                            <li key={idx} className="bg-[#FFF5F8] rounded p-1.5 border border-rose-100">
                              <span className="font-semibold text-slate-800">{src.source}: </span>
                              <span>{src.snippet}</span>
                            </li>
                          ))}
                        </ul>
                      </details>
                    )}
                  </div>
                </div>

                {msg.role === "assistant" &&
                  msg.suggested_doctors &&
                  msg.suggested_doctors.length > 0 && (
                    <div className="space-y-1.5 pl-9">
                      <p className="text-[11px] font-semibold text-slate-500">
                        Recommended Specialists:
                      </p>
                      {msg.suggested_doctors.slice(0, 3).map((doc) => (
                        <DoctorCard key={doc.id} doctor={doc} variant="mini" />
                      ))}
                    </div>
                  )}
              </div>
            ))}

            {sending && (
              <div className="flex items-end gap-2 justify-start">
                <AiGirlAvatar className="w-7 h-7 shrink-0" wave={false} />
                <div className="bg-white border border-rose-100 rounded-2xl px-3.5 py-2.5 shadow-sm flex items-center gap-1.5">
                  <span className="w-1.5 h-1.5 bg-[#E11D6C] rounded-full animate-bounce" />
                  <span className="w-1.5 h-1.5 bg-[#E11D6C] rounded-full animate-bounce [animation-delay:150ms]" />
                  <span className="w-1.5 h-1.5 bg-[#E11D6C] rounded-full animate-bounce [animation-delay:300ms]" />
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={handleSubmit}
            className="p-2.5 bg-white border-t border-rose-100 flex items-center gap-2"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type in any language..."
              className="flex-1 px-3.5 py-2 rounded-full border border-rose-200 text-xs focus:outline-none focus:border-[#E11D6C]"
            />
            <button
              type="submit"
              disabled={!input.trim() || sending}
              aria-label="Send message"
              className="p-2.5 rounded-full bg-[#E11D6C] text-white hover:bg-[#BE185D] disabled:opacity-50 transition-colors"
            >
              <Send className="w-4 h-4" />
            </button>
          </form>
        </section>
      )}
    </div>
  );
}
