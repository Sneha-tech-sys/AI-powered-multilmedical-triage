import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Activity, AlertTriangle, Bell, CalendarClock, Heart, MapPin, Phone, Pill, RefreshCw, ShieldCheck } from "lucide-react";
import api, { extractErrorMessage } from "../services/api";
import { Card, EmptyState, StatusBadge, formatTime12 } from "../components/care/ui";

const MOOD_EMOJI = { 1: "😢", 2: "😟", 3: "😐", 4: "🙂", 5: "😄" };
const DOSE_LABEL = {
  taken: "✓ Taken",
  skipped: "Skipped",
  missed: "⚠ Missed",
  due: "⏰ Due now",
  upcoming: "Later",
};

function ago(iso) {
  const mins = Math.round((Date.now() - new Date(iso).getTime()) / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  if (mins < 1440) return `${Math.round(mins / 60)} h ago`;
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

/** Public, read-only caregiver dashboard opened from the private link the patient shares. */
export default function FamilyDashboard() {
  const { token } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [updated, setUpdated] = useState(null);

  const load = useCallback(async () => {
    try {
      const res = await api.get(`/api/family/${encodeURIComponent(token)}`);
      setData(res.data);
      setError("");
      setUpdated(new Date());
    } catch (err) {
      setError(extractErrorMessage(err, "Could not load this dashboard."));
    }
  }, [token]);

  useEffect(() => {
    load();
    const id = setInterval(load, 60_000);
    return () => clearInterval(id);
  }, [load]);

  if (error && !data) {
    return (
      <div className="max-w-xl mx-auto px-4 py-20 text-center">
        <AlertTriangle className="w-12 h-12 mx-auto text-amber-500 mb-3" />
        <h1 className="text-2xl font-bold text-ink-900">Link not valid</h1>
        <p className="text-slate-600 mt-2">{error} Ask your family member to share a new link from MediCare AI → My Care → Family.</p>
      </div>
    );
  }
  if (!data) {
    return (
      <div className="min-h-[60vh] grid place-items-center" role="status">
        <span className="w-10 h-10 rounded-full border-[3px] border-brand-100 border-t-brand-600 animate-spin" />
      </div>
    );
  }

  const activeSOS = data.sos.filter((s) => s.status === "active");
  const latestMood = data.checkins[0];
  const { dose_counts: dc, adherence } = data;

  return (
    <div className="max-w-6xl mx-auto px-3 sm:px-6 lg:px-8 py-6 sm:py-10 space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow"><ShieldCheck className="w-4 h-4" /> Private family view</p>
          <h1 className="font-heading text-3xl sm:text-4xl font-extrabold text-ink-900 mt-1">
            {data.patient.name}
            {data.patient.age ? <span className="text-slate-500 font-semibold text-2xl"> · {data.patient.age} yrs</span> : null}
          </h1>
          <p className="text-slate-600 mt-1">
            Hi {data.viewer.name} ({data.viewer.relation}) — here's how they're doing today.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {data.patient.phone && (
            <a href={`tel:${data.patient.phone}`} className="btn-primary">
              <Phone className="w-4 h-4" /> Call {data.patient.name.split(" ")[0]}
            </a>
          )}
          <button type="button" onClick={load} className="btn-outline" aria-label="Refresh">
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>
      {updated && <p className="text-xs text-slate-500 -mt-3">Auto-refreshes every minute · updated {updated.toLocaleTimeString("en-IN")}</p>}

      {activeSOS.length > 0 && (
        <div role="alert" className="rounded-2xl bg-red-600 text-white p-5 flex flex-wrap items-center gap-4">
          <AlertTriangle className="w-8 h-8 shrink-0" />
          <div className="flex-1 min-w-[200px]">
            <p className="text-xl font-extrabold">Active SOS — {ago(activeSOS[0].created_at)}</p>
            <p className="text-red-100">{activeSOS[0].message}</p>
          </div>
          {activeSOS[0].latitude != null && (
            <a
              href={`https://maps.google.com/?q=${activeSOS[0].latitude},${activeSOS[0].longitude}`}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-white text-red-700 font-bold"
            >
              <MapPin className="w-4 h-4" /> Open location
            </a>
          )}
          <a href="tel:108" className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-ink-900 text-white font-bold">
            <Phone className="w-4 h-4" /> 108
          </a>
        </div>
      )}

      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-soft">
          <p className="text-sm font-semibold text-slate-600">Medicines today</p>
          <p className="text-4xl font-extrabold text-ink-900 mt-1">
            {dc.taken}<span className="text-xl text-slate-500">/{data.doses.length}</span>
          </p>
          <p className="text-sm text-slate-600">taken{dc.missed ? ` · ${dc.missed} missed` : ""}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-soft">
          <p className="text-sm font-semibold text-slate-600">7-day adherence</p>
          <p className="text-4xl font-extrabold text-ink-900 mt-1">
            {adherence.percent ?? "—"}{adherence.percent != null && <span className="text-xl">%</span>}
          </p>
          <p className="text-sm text-slate-600">{adherence.taken} of {adherence.total} doses</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-soft">
          <p className="text-sm font-semibold text-slate-600">Latest mood</p>
          <p className="text-4xl mt-1">{latestMood ? MOOD_EMOJI[latestMood.mood] : "—"}</p>
          <p className="text-sm text-slate-600">{latestMood ? ago(latestMood.created_at) : "No check-in yet"}</p>
        </div>
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-soft">
          <p className="text-sm font-semibold text-slate-600">Next appointment</p>
          {data.appointments[0] ? (
            <>
              <p className="text-lg font-bold text-ink-900 mt-1">{data.appointments[0].doctor_name}</p>
              <p className="text-sm text-slate-600">
                {data.appointments[0].date} · {formatTime12(data.appointments[0].time)}
              </p>
            </>
          ) : (
            <p className="text-lg font-bold text-ink-900 mt-1">None</p>
          )}
        </div>
      </div>

      <div className="grid lg:grid-cols-2 gap-5">
        <Card title="Today's medicine schedule" icon={Pill}>
          {data.doses.length === 0 ? (
            <EmptyState icon={Pill} title="No medicines scheduled" />
          ) : (
            <ul className="divide-y divide-slate-100">
              {data.doses.map((d) => (
                <li key={`${d.medication_id}-${d.time}`} className="py-2.5 flex items-center gap-3">
                  <span className="w-20 font-bold text-ink-900">{formatTime12(d.time)}</span>
                  <span className="flex-1 text-ink-800">{d.name} <span className="text-slate-500 text-sm">{d.dosage}</span></span>
                  <span className={`text-sm font-semibold ${d.status === "missed" ? "text-red-700" : d.status === "taken" ? "text-emerald-700" : "text-slate-600"}`}>
                    {DOSE_LABEL[d.status]}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Latest vitals" icon={Activity}>
          {data.vitals.length === 0 ? (
            <EmptyState icon={Activity} title="No readings yet" />
          ) : (
            <ul className="divide-y divide-slate-100">
              {data.vitals.map((v) => (
                <li key={v.kind} className="py-2.5 flex items-center justify-between gap-2">
                  <span className="text-ink-800">{v.label}</span>
                  <span className="flex items-center gap-2">
                    <strong className="text-ink-900">{v.display}</strong>
                    <StatusBadge status={v.status} />
                    <span className="text-xs text-slate-500 hidden sm:inline">{ago(v.recorded_at)}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Recent check-ins" icon={Heart}>
          {data.checkins.length === 0 ? (
            <EmptyState icon={Heart} title="No check-ins yet" />
          ) : (
            <ul className="space-y-3">
              {data.checkins.map((c, i) => (
                <li key={i} className="flex gap-3">
                  <span className="text-2xl">{MOOD_EMOJI[c.mood]}</span>
                  <div>
                    <p className="text-sm font-semibold text-ink-900">{ago(c.created_at)}</p>
                    {c.message && <p className="text-sm text-slate-600">“{c.message}”</p>}
                    {c.flags?.length > 0 && (
                      <p className="text-xs font-semibold text-amber-800 mt-0.5">Needs attention: {c.flags.join(", ").replace(/_/g, " ")}</p>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Alerts" icon={Bell}>
          {data.alerts.length === 0 ? (
            <EmptyState icon={Bell} title="No alerts — all calm 🌿" />
          ) : (
            <ul className="space-y-2">
              {data.alerts.map((a, i) => (
                <li key={i} className="rounded-xl border border-slate-100 p-3 text-sm">
                  <p className="text-ink-800">{a.message}</p>
                  <p className="text-xs text-slate-500 mt-1">{a.kind.replace(/_/g, " ")} · {ago(a.created_at)}</p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {data.appointments.length > 0 && (
        <Card title="Upcoming appointments" icon={CalendarClock}>
          <ul className="divide-y divide-slate-100">
            {data.appointments.map((a) => (
              <li key={a.id} className="py-2.5 flex flex-wrap gap-2 justify-between">
                <span className="font-semibold text-ink-900">{a.doctor_name} <span className="text-slate-500 font-normal">· {a.specialty}</span></span>
                <span className="text-slate-700">{a.date} at {formatTime12(a.time)} · {a.hospital}</span>
              </li>
            ))}
          </ul>
        </Card>
      )}

      <p className="text-xs text-slate-500 text-center">
        This private link was shared by {data.patient.name}. Don't forward it. Health guidance only — not a diagnosis.
      </p>
    </div>
  );
}
