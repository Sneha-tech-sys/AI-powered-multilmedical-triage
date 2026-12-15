import { useEffect, useRef } from "react";
import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { useSeniorMode } from "../context/SeniorModeContext";
import { speakText } from "../hooks/useSpeech";

const POLL_MS = 60_000;
const ANNOUNCED_KEY = "medicare_announced_doses";

function loadAnnounced() {
  try {
    return new Set(JSON.parse(sessionStorage.getItem(ANNOUNCED_KEY) || "[]"));
  } catch {
    return new Set();
  }
}

/** Ask once (from a click) so the browser allows system notifications for dose reminders. */
export async function enableReminderNotifications() {
  if (!("Notification" in window)) return "unsupported";
  if (Notification.permission === "granted") return "granted";
  return Notification.requestPermission();
}

/**
 * While the site is open, checks every minute for doses that are due and reminds the patient
 * with a spoken message, a toast, and (if permitted) a system notification.
 */
export default function ReminderEngine() {
  const { user, isAuthenticated } = useAuth();
  const { showToast } = useToast();
  const { voiceReplies } = useSeniorMode();
  const announced = useRef(loadAnnounced());

  useEffect(() => {
    if (!isAuthenticated || user?.role !== "patient") return undefined;
    let cancelled = false;
    const firstName = (user.full_name || "").split(" ")[0];

    const check = async () => {
      try {
        const res = await api.get("/api/care/medications/today");
        if (cancelled) return;
        const due = res.data.doses.filter(
          (d) => d.status === "due" && !announced.current.has(`${d.date}-${d.medication_id}-${d.time}`)
        );
        if (due.length === 0) return;
        due.forEach((d) => announced.current.add(`${d.date}-${d.medication_id}-${d.time}`));
        sessionStorage.setItem(ANNOUNCED_KEY, JSON.stringify([...announced.current]));

        const names = due.map((d) => `${d.name}${d.dosage ? ` (${d.dosage})` : ""}`).join(", ");
        const text = `${firstName} ji, dawai ka samay ho gaya hai: ${names}. Lene ke baad "Le li" dabaiye.`;
        showToast(`⏰ ${text}`, "info", 15000);
        if (voiceReplies) speakText(text);
        if ("Notification" in window && Notification.permission === "granted") {
          new Notification("Dawai ka samay · Medicine time", { body: names, icon: "/favicon.svg", tag: "medicare-dose" });
        }
      } catch {
        // Silent: reminders must never break the page
      }
    };

    check();
    const id = setInterval(check, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(id);
    };
  }, [isAuthenticated, user, showToast, voiceReplies]);

  return null;
}
