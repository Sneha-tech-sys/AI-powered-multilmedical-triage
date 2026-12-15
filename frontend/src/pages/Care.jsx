import { useCallback, useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Activity, Bell, Brain, FileText, Heart, Home as HomeIcon, Pill, Users } from "lucide-react";
import api, { extractErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useSeniorMode } from "../context/SeniorModeContext";
import SaathiAssistant from "../components/care/SaathiAssistant";
import TodayPanel from "../components/care/TodayPanel";
import MedicinesPanel from "../components/care/MedicinesPanel";
import VitalsPanel from "../components/care/VitalsPanel";
import RecordsPanel from "../components/care/RecordsPanel";
import FamilyPanel from "../components/care/FamilyPanel";
import CheckInPanel from "../components/care/CheckInPanel";
import BrainGame from "../components/care/BrainGame";
import { openSOS } from "../components/SOSButton";
import { enableReminderNotifications } from "../components/ReminderEngine";

const TABS = [
  { key: "today", label: "Aaj", sub: "Today", icon: HomeIcon },
  { key: "medicines", label: "Dawai", sub: "Medicines", icon: Pill },
  { key: "vitals", label: "BP / Sugar", sub: "Vitals", icon: Activity },
  { key: "records", label: "Reports", sub: "AI explain", icon: FileText },
  { key: "family", label: "Parivaar", sub: "Family", icon: Users },
  { key: "checkin", label: "Check-in", sub: "Mood", icon: Heart },
  { key: "games", label: "Games", sub: "Brain", icon: Brain },
];

const LANGS = [
  { key: "Hinglish", label: "Hinglish" },
  { key: "Hindi", label: "हिंदी" },
  { key: "English", label: "English" },
];

export default function Care() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const { seniorMode, toggleSeniorMode } = useSeniorMode();
  const [params, setParams] = useSearchParams();
  const tab = TABS.some((t) => t.key === params.get("tab")) ? params.get("tab") : "today";
  const [overview, setOverview] = useState(null);
  const [language, setLanguage] = useState(() => localStorage.getItem("medicare_care_lang") || "Hinglish");
  const [notifState, setNotifState] = useState(() => ("Notification" in window ? Notification.permission : "unsupported"));

  const load = useCallback(async () => {
    try {
      const res = await api.get("/api/care/overview");
      setOverview(res.data);
    } catch (err) {
      showToast(extractErrorMessage(err, "Could not load your care data."), "error");
    }
  }, [showToast]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    localStorage.setItem("medicare_care_lang", language);
  }, [language]);

  const goTo = (key) => setParams(key === "today" ? {} : { tab: key });
  const firstName = (user?.full_name || "").split(" ")[0];
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Suprabhat" : hour < 17 ? "Namaste" : "Shubh sandhya";

  return (
    <div className="max-w-7xl mx-auto px-3 sm:px-6 lg:px-8 py-5 sm:py-8 space-y-5 sm:space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">Meri Dekhbhaal · My Care</p>
          <h1 className="font-heading text-3xl sm:text-4xl font-extrabold text-ink-900 mt-1">
            {greeting}, {firstName} ji 🙏
          </h1>
          <p className="text-slate-600 mt-1 text-base">
            {new Date().toLocaleDateString("en-IN", { weekday: "long", day: "numeric", month: "long" })}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl border border-slate-200 p-1 bg-white" role="group" aria-label="AI reply language">
            {LANGS.map((l) => (
              <button
                key={l.key}
                type="button"
                onClick={() => setLanguage(l.key)}
                aria-pressed={language === l.key}
                className={`px-3 py-1.5 rounded-lg text-sm font-semibold ${
                  language === l.key ? "bg-brand-600 text-white" : "text-ink-700 hover:text-brand-700"
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={toggleSeniorMode}
            aria-pressed={seniorMode}
            className={`px-3 py-2 rounded-xl border-2 text-sm font-bold ${
              seniorMode ? "bg-ink-900 border-ink-900 text-white" : "border-slate-200 text-ink-800 hover:border-brand-600"
            }`}
          >
            Aa+ Bada text
          </button>
          {notifState !== "granted" && notifState !== "unsupported" && (
            <button
              type="button"
              onClick={async () => setNotifState(await enableReminderNotifications())}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border-2 border-amber-300 bg-amber-50 text-amber-900 text-sm font-bold"
            >
              <Bell className="w-4 h-4" /> Reminder notifications on karein
            </button>
          )}
        </div>
      </div>

      <SaathiAssistant language={language} onChanged={load} onSOS={openSOS} />

      <nav aria-label="Care sections" className="-mx-3 px-3 sm:mx-0 sm:px-0 overflow-x-auto">
        <div className="flex gap-2 min-w-max">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = tab === t.key;
            const badge =
              t.key === "today" && overview ? overview.dose_counts.due + overview.dose_counts.missed : 0;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => goTo(t.key)}
                aria-current={active ? "page" : undefined}
                className={`relative flex items-center gap-2 px-4 py-3 rounded-2xl border-2 transition-colors ${
                  active ? "bg-brand-600 border-brand-600 text-white" : "bg-white border-slate-200 text-ink-800 hover:border-brand-400"
                }`}
              >
                <Icon className="w-5 h-5" />
                <span className="text-left leading-tight">
                  <span className="block font-bold">{t.label}</span>
                  <span className={`block text-[11px] ${active ? "text-brand-100" : "text-slate-500"}`}>{t.sub}</span>
                </span>
                {badge > 0 && (
                  <span className="absolute -top-2 -right-2 min-w-[22px] h-[22px] px-1 rounded-full bg-red-600 text-white text-xs font-bold grid place-items-center">
                    {badge}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </nav>

      {!overview ? (
        <div className="min-h-[30vh] grid place-items-center" role="status">
          <span className="w-10 h-10 rounded-full border-[3px] border-brand-100 border-t-brand-600 animate-spin" />
        </div>
      ) : (
        <div>
          {tab === "today" && <TodayPanel overview={overview} onChanged={load} goTo={goTo} />}
          {tab === "medicines" && <MedicinesPanel onChanged={load} />}
          {tab === "vitals" && <VitalsPanel onChanged={load} />}
          {tab === "records" && <RecordsPanel language={language} />}
          {tab === "family" && <FamilyPanel language={language} />}
          {tab === "checkin" && <CheckInPanel checkins={overview.checkins} language={language} onChanged={load} />}
          {tab === "games" && <BrainGame />}
        </div>
      )}
    </div>
  );
}
