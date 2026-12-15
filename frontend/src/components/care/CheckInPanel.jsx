import { useState } from "react";
import { Heart, Phone, Volume2 } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { useSeniorMode } from "../../context/SeniorModeContext";
import { speakText, useSpeechRecognition } from "../../hooks/useSpeech";
import MicButton from "../MicButton";
import { BigButton, Card, inputClass } from "./ui";

const MOODS = [
  { v: 1, emoji: "😢", label: "Bahut udaas" },
  { v: 2, emoji: "😟", label: "Thoda udaas" },
  { v: 3, emoji: "😐", label: "Theek-thaak" },
  { v: 4, emoji: "🙂", label: "Accha" },
  { v: 5, emoji: "😄", label: "Bahut accha" },
];

export default function CheckInPanel({ checkins, language, onChanged }) {
  const { showToast } = useToast();
  const { speechLang, voiceReplies } = useSeniorMode();
  const [mood, setMood] = useState(null);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);

  const speech = useSpeechRecognition({
    lang: speechLang,
    onResult: (t) => setMessage((m) => (m ? `${m} ${t}` : t)),
  });

  const submit = async () => {
    if (!mood) {
      showToast("Pehle ek chehra chuniye 🙂", "error");
      return;
    }
    setBusy(true);
    try {
      const res = await api.post("/api/care/checkin", { mood, message: message.trim() || null, language });
      setResult(res.data);
      if (voiceReplies) speakText(res.data.ai_reply);
      setMood(null);
      setMessage("");
      onChanged();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="grid lg:grid-cols-[1.4fr,1fr] gap-5">
      <Card title="Aaj aap kaisa mehsoos kar rahe hain?" icon={Heart}>
        <div className="grid grid-cols-5 gap-2 sm:gap-3" role="radiogroup" aria-label="Mood">
          {MOODS.map((m) => (
            <button
              key={m.v}
              type="button"
              role="radio"
              aria-checked={mood === m.v}
              onClick={() => setMood(m.v)}
              className={`flex flex-col items-center gap-1 rounded-2xl border-2 py-3 transition-colors ${
                mood === m.v ? "border-brand-600 bg-brand-50" : "border-slate-200 hover:border-brand-300"
              }`}
            >
              <span className="text-3xl sm:text-4xl" aria-hidden="true">{m.emoji}</span>
              <span className="text-[11px] sm:text-xs font-semibold text-ink-800 text-center leading-tight">{m.label}</span>
            </button>
          ))}
        </div>

        <div className="mt-5">
          <label htmlFor="checkin-msg" className="block text-sm font-semibold text-ink-800 mb-1.5">
            Kuch batana chahenge? (bolkar ya likhkar)
          </label>
          <div className="flex gap-2 items-start">
            <textarea
              id="checkin-msg"
              rows={3}
              className={inputClass}
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              placeholder={speech.listening ? speech.interim || "Boliye…" : "e.g. Aaj neend acchi aayi, ghutne me thoda dard hai…"}
            />
            <MicButton listening={speech.listening} supported={speech.supported} onClick={speech.toggle} />
          </div>
        </div>

        <BigButton className="w-full mt-5" loading={busy} onClick={submit}>
          Saathi ko batayein
        </BigButton>

        {result && (
          <div className="mt-5 rounded-2xl bg-brand-50 border border-brand-200 p-4 space-y-3" aria-live="polite">
            <p className="text-lg text-ink-900 leading-relaxed whitespace-pre-line">{result.ai_reply}</p>
            <div className="flex flex-wrap gap-2 items-center">
              <button type="button" onClick={() => speakText(result.ai_reply)} className="inline-flex items-center gap-1 text-sm font-semibold text-brand-700">
                <Volume2 className="w-4 h-4" /> Suniye
              </button>
              {result.family_notified && (
                <span className="text-sm font-semibold text-ink-700">· Parivaar ko bata diya gaya hai ❤️</span>
              )}
            </div>
            {result.flags?.includes("self_harm_risk") && (
              <a href="tel:14416" className="inline-flex items-center gap-2 px-4 py-3 rounded-xl bg-red-600 text-white font-bold">
                <Phone className="w-5 h-5" /> Tele-MANAS 14416 call karein
              </a>
            )}
          </div>
        )}
      </Card>

      <Card title="Pichhle din" icon={Heart}>
        {checkins.length === 0 ? (
          <p className="text-slate-600">Roz check-in karne se Saathi aapko behtar samajh paati hai.</p>
        ) : (
          <ul className="space-y-3">
            {checkins.map((c, i) => {
              const m = MOODS.find((x) => x.v === c.mood);
              return (
                <li key={i} className="flex gap-3 items-start">
                  <span className="text-3xl" aria-label={m?.label}>{m?.emoji}</span>
                  <div className="min-w-0">
                    <p className="text-sm font-semibold text-ink-900">
                      {new Date(c.created_at).toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "short" })}
                    </p>
                    {c.message && <p className="text-sm text-slate-600 line-clamp-2">“{c.message}”</p>}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
  );
}
