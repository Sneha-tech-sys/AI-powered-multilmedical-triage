import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { CalendarCheck, Send, Siren, Sparkles, Volume2 } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { useSeniorMode } from "../../context/SeniorModeContext";
import { speakText, stopSpeaking, useSpeechRecognition } from "../../hooks/useSpeech";
import MicButton from "../MicButton";
import AiGirlAvatar from "../AiGirlAvatar";

const SUGGESTIONS = [
  "Aaj kaunsi dawai baaki hai?",
  "Maine dawai le li",
  "Mera BP 130/85 hai",
  "Mera agla appointment kab hai?",
];

/**
 * Saathi — voice-first AI agent that acts on the patient's own data
 * (medicines, vitals, appointments, family, SOS).
 */
export default function SaathiAssistant({ language, onChanged, onSOS }) {
  const navigate = useNavigate();
  const { speechLang, voiceReplies } = useSeniorMode();
  const [turns, setTurns] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [lastActions, setLastActions] = useState([]);
  const historyRef = useRef([]);

  const ask = async (message) => {
    const clean = message.trim();
    if (!clean || busy) return;
    setText("");
    setBusy(true);
    setTurns((t) => [...t, { role: "user", content: clean }]);
    try {
      const res = await api.post("/api/care/assistant", {
        message: clean,
        language,
        history: historyRef.current.slice(-8),
      });
      const { reply, actions = [] } = res.data;
      historyRef.current = [...historyRef.current, { role: "user", content: clean }, { role: "assistant", content: reply }];
      setTurns((t) => [...t, { role: "assistant", content: reply, urgency: res.data.urgency }]);
      setLastActions(actions);
      if (voiceReplies) speakText(reply);
      if (actions.some((a) => ["dose_logged", "vital_logged", "appointment_booked", "sos_raised"].includes(a.type))) {
        onChanged?.();
      }
      if (actions.some((a) => a.type === "sos_suggested")) onSOS?.();
      const nav = actions.find((a) => a.type === "navigate");
      if (nav?.to) setTimeout(() => navigate(nav.to), 2500);
    } catch (err) {
      const msg = extractErrorMessage(err, "Saathi is not reachable right now.");
      setTurns((t) => [...t, { role: "assistant", content: msg }]);
    } finally {
      setBusy(false);
    }
  };

  const speech = useSpeechRecognition({ lang: speechLang, onResult: ask });
  const lastReply = [...turns].reverse().find((t) => t.role === "assistant");
  const lastUser = [...turns].reverse().find((t) => t.role === "user");
  const booked = lastActions.find((a) => a.type === "appointment_booked");

  return (
    <section
      aria-label="Saathi voice assistant"
      className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-ink-900 via-ink-800 to-brand-900 text-white p-5 sm:p-8 shadow-lift"
    >
      <div className="grid md:grid-cols-[auto,1fr] gap-6 items-center">
        <div className="flex flex-col items-center gap-3">
          <MicButton
            size="xl"
            listening={speech.listening}
            supported={speech.supported}
            onClick={speech.toggle}
            disabled={busy}
            label={speech.listening ? "Stop listening" : "Tap and talk to Saathi"}
          />
          <span className="text-sm font-semibold text-brand-100">
            {speech.listening ? "Sun rahi hoon…" : busy ? "Soch rahi hoon…" : "Dabaiye aur boliye"}
          </span>
        </div>

        <div className="min-w-0">
          <div className="flex items-center gap-3 mb-3">
            <AiGirlAvatar className="w-11 h-11 shrink-0" wave={false} />
            <div>
              <h2 className="font-heading text-xl sm:text-2xl font-extrabold text-white flex items-center gap-2">
                Saathi <Sparkles className="w-5 h-5 text-amber-300" />
              </h2>
              <p className="text-sm text-brand-100">
                Aapki AI sahayak — dawai, BP/sugar, appointment, parivaar, sab bolkar
              </p>
            </div>
          </div>

          <div className="min-h-[88px] rounded-2xl bg-white/10 border border-white/15 p-4 space-y-2" aria-live="polite">
            {speech.listening && speech.interim ? (
              <p className="text-lg text-white/90 italic">“{speech.interim}”</p>
            ) : lastReply ? (
              <>
                {lastUser && <p className="text-sm text-brand-100">Aap: “{lastUser.content}”</p>}
                <p className={`text-lg leading-relaxed ${lastReply.urgency === "high" ? "text-red-200 font-semibold" : "text-white"}`}>
                  {lastReply.content}
                </p>
                <button
                  type="button"
                  onClick={() => (stopSpeaking(), speakText(lastReply.content))}
                  className="inline-flex items-center gap-1 text-sm font-semibold text-brand-200 hover:text-white"
                >
                  <Volume2 className="w-4 h-4" /> Dobara suniye
                </button>
              </>
            ) : (
              <p className="text-lg text-white/80">
                Namaste! Boliye — jaise “Maine subah ki dawai le li” ya “Mera sugar 140 hai”.
              </p>
            )}
            {speech.error && <p className="text-sm text-amber-200">{speech.error}</p>}
          </div>

          {booked && (
            <div className="mt-3 flex flex-wrap items-center gap-3 rounded-xl bg-emerald-500/15 border border-emerald-300/30 px-4 py-3">
              <CalendarCheck className="w-5 h-5 text-emerald-300" />
              <span className="text-sm">
                Appointment booked{booked.doctor ? ` with ${booked.doctor}` : ""} — {booked.date} {booked.time}
              </span>
              <Link to={booked.payment_url} className="ml-auto text-sm font-bold underline text-emerald-200">
                Pay &amp; confirm →
              </Link>
            </div>
          )}
          {lastActions.some((a) => a.type === "sos_suggested") && (
            <button
              type="button"
              onClick={onSOS}
              className="mt-3 w-full inline-flex items-center justify-center gap-2 rounded-xl bg-red-600 hover:bg-red-700 px-4 py-3 font-bold"
            >
              <Siren className="w-5 h-5" /> SOS — parivaar ko alert karein
            </button>
          )}

          <div className="mt-3 flex flex-wrap gap-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => ask(s)}
                disabled={busy}
                className="px-3 py-1.5 rounded-full bg-white/10 hover:bg-white/20 border border-white/15 text-sm"
              >
                {s}
              </button>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              ask(text);
            }}
            className="mt-3 flex gap-2"
          >
            <input
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Ya yahan likhiye…"
              aria-label="Type a message to Saathi"
              className="flex-1 min-w-0 px-4 py-3 rounded-xl bg-white text-ink-900 text-base placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-brand-300"
            />
            <button
              type="submit"
              disabled={!text.trim() || busy}
              aria-label="Send"
              className="px-4 rounded-xl bg-brand-500 hover:bg-brand-400 disabled:opacity-50"
            >
              <Send className="w-5 h-5" />
            </button>
          </form>
        </div>
      </div>
    </section>
  );
}
