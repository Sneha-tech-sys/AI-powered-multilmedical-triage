import { useCallback, useEffect, useRef, useState } from "react";
import { CheckCircle2, Phone, Siren, X } from "lucide-react";
import api, { extractErrorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";

const COUNTDOWN = 5;

/** Open the SOS dialog from anywhere: window.dispatchEvent(new Event("medicare:sos")). */
export function openSOS() {
  window.dispatchEvent(new Event("medicare:sos"));
}

function getLocation() {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve(null);
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ latitude: pos.coords.latitude, longitude: pos.coords.longitude }),
      () => resolve(null),
      { enableHighAccuracy: true, timeout: 6000, maximumAge: 60000 }
    );
  });
}

/**
 * Floating SOS for logged-in patients. A 5-second countdown with Cancel prevents accidental alerts;
 * then the family is alerted with location, and 108 is one tap away.
 */
export default function SOSButton() {
  const { user, isAuthenticated } = useAuth();
  const [open, setOpen] = useState(false);
  const [count, setCount] = useState(COUNTDOWN);
  const [phase, setPhase] = useState("countdown"); // countdown | sending | sent | error
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const timerRef = useRef(null);
  const locationRef = useRef(null);

  const start = useCallback(() => {
    setOpen(true);
    setPhase("countdown");
    setCount(COUNTDOWN);
    setResult(null);
    setError("");
    locationRef.current = getLocation();
  }, []);

  useEffect(() => {
    window.addEventListener("medicare:sos", start);
    return () => window.removeEventListener("medicare:sos", start);
  }, [start]);

  const send = useCallback(async () => {
    clearInterval(timerRef.current);
    setPhase("sending");
    try {
      const loc = await locationRef.current;
      const res = await api.post("/api/care/sos", {
        ...(loc || {}),
        message: "SOS button pressed — needs urgent help.",
        trigger: "button",
      });
      setResult(res.data);
      setPhase("sent");
    } catch (err) {
      setError(extractErrorMessage(err, "Could not send the alert."));
      setPhase("error");
    }
  }, []);

  useEffect(() => {
    if (!open || phase !== "countdown") return undefined;
    timerRef.current = setInterval(() => {
      setCount((c) => {
        if (c <= 1) {
          clearInterval(timerRef.current);
          send();
          return 0;
        }
        return c - 1;
      });
    }, 1000);
    return () => clearInterval(timerRef.current);
  }, [open, phase, send]);

  const close = () => {
    clearInterval(timerRef.current);
    setOpen(false);
  };

  const resolve = async () => {
    try {
      if (result?.id) await api.post(`/api/care/sos/${result.id}/resolve`);
    } finally {
      close();
    }
  };

  if (!isAuthenticated || user?.role !== "patient") return null;

  return (
    <>
      <button
        type="button"
        onClick={start}
        aria-label="SOS emergency alert"
        className="sos-pulse fixed z-40 left-4 bottom-20 lg:bottom-6 w-16 h-16 rounded-full bg-red-600 hover:bg-red-700 text-white font-extrabold shadow-lift flex flex-col items-center justify-center"
      >
        <Siren className="w-6 h-6" />
        <span className="text-[11px] leading-none mt-0.5">SOS</span>
      </button>

      {open && (
        <div className="fixed inset-0 z-[60] bg-ink-950/70 backdrop-blur-sm grid place-items-center p-4" role="dialog" aria-modal="true" aria-labelledby="sos-title">
          <div className="w-full max-w-md bg-white rounded-3xl shadow-lift overflow-hidden">
            <div className="bg-red-600 text-white px-6 py-5 flex items-center justify-between">
              <h2 id="sos-title" className="text-2xl font-extrabold text-white flex items-center gap-2">
                <Siren className="w-7 h-7" /> Emergency SOS
              </h2>
              {phase !== "sending" && (
                <button type="button" onClick={close} aria-label="Close" className="p-1 rounded-lg hover:bg-white/20">
                  <X className="w-6 h-6" />
                </button>
              )}
            </div>

            <div className="p-6 space-y-5 text-center">
              {phase === "countdown" && (
                <>
                  <p className="text-lg text-ink-800">Parivaar ko aapki location ke saath alert</p>
                  <p className="text-7xl font-extrabold text-red-600 tabular-nums" aria-live="assertive">{count}</p>
                  <p className="text-lg text-ink-800">second me jayega</p>
                  <div className="grid grid-cols-2 gap-3">
                    <button type="button" onClick={close} className="py-4 rounded-2xl border-2 border-slate-300 text-lg font-bold text-ink-800 hover:bg-slate-50">
                      Cancel
                    </button>
                    <button type="button" onClick={send} className="py-4 rounded-2xl bg-red-600 text-white text-lg font-bold hover:bg-red-700">
                      Abhi bhejein
                    </button>
                  </div>
                </>
              )}
              {phase === "sending" && <p className="text-xl font-semibold text-ink-800 py-6">Alert bhej rahe hain…</p>}
              {phase === "sent" && (
                <>
                  <CheckCircle2 className="w-16 h-16 mx-auto text-emerald-600" />
                  <p className="text-xl font-bold text-ink-900">
                    {result?.contacts_alerted
                      ? `${result.contacts_alerted} family member${result.contacts_alerted > 1 ? "s" : ""} ko alert bheja gaya`
                      : "Alert save hua — lekin koi family contact nahi juda hai"}
                  </p>
                  {!result?.contacts_alerted && (
                    <p className="text-slate-600">My Care → Family me contact jodiye taaki agli baar unhe turant alert jaye.</p>
                  )}
                </>
              )}
              {phase === "error" && <p className="text-lg text-red-700">{error}</p>}

              <a href="tel:108" className="flex items-center justify-center gap-3 w-full py-4 rounded-2xl bg-ink-900 text-white text-xl font-extrabold hover:bg-ink-800">
                <Phone className="w-6 h-6" /> Ambulance 108 call karein
              </a>
              {phase === "sent" && (
                <button type="button" onClick={resolve} className="w-full py-3 rounded-2xl border-2 border-emerald-600 text-emerald-700 text-lg font-bold hover:bg-emerald-50">
                  Main theek hoon — alert band karein
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
