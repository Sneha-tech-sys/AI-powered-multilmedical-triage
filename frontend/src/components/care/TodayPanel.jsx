import { useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  CalendarClock,
  Check,
  Pill,
  SkipForward,
  Smile,
  TrendingUp,
  Video,
} from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { BigButton, Card, EmptyState, StatusBadge, formatTime12, timeOfDayLabel } from "./ui";

const DOSE_STYLE = {
  taken: { cls: "border-emerald-200 bg-emerald-50", label: "✓ Le li · Taken" },
  skipped: { cls: "border-slate-200 bg-slate-50", label: "Skipped" },
  missed: { cls: "border-red-200 bg-red-50", label: "⚠ Chhoot gayi · Missed" },
  due: { cls: "border-amber-300 bg-amber-50 ring-2 ring-amber-200", label: "⏰ Abhi leni hai · Due now" },
  upcoming: { cls: "border-slate-200 bg-white", label: "Baad me · Later" },
};

export default function TodayPanel({ overview, onChanged, goTo }) {
  const { showToast } = useToast();
  const [busyKey, setBusyKey] = useState("");

  const logDose = async (dose, status) => {
    const key = `${dose.medication_id}-${dose.time}`;
    setBusyKey(key);
    try {
      await api.post(`/api/care/medications/${dose.medication_id}/log`, {
        date: dose.date,
        time: dose.time,
        status,
      });
      showToast(status === "taken" ? `Shabaash! ${dose.name} le li ✓` : `${dose.name} skipped`, "success");
      onChanged();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setBusyKey("");
    }
  };

  const { doses, adherence, vitals, appointments, checked_in_today: checkedIn } = overview;
  const nextAppt = appointments[0];

  return (
    <div className="grid lg:grid-cols-[1.4fr,1fr] gap-5">
      <Card
        title="Aaj ki dawaiyan · Today's medicines"
        icon={Pill}
        action={
          <button type="button" onClick={() => goTo("medicines")} className="text-sm font-semibold text-brand-700 hover:underline">
            Manage
          </button>
        }
      >
        {doses.length === 0 ? (
          <EmptyState
            icon={Pill}
            title="Koi dawai schedule nahi hai"
            text="Add your medicines — or scan your prescription — and we'll remind you on time."
          />
        ) : (
          <ul className="space-y-3">
            {doses.map((d) => {
              const style = DOSE_STYLE[d.status] || DOSE_STYLE.upcoming;
              const key = `${d.medication_id}-${d.time}`;
              const actionable = ["due", "missed", "upcoming"].includes(d.status);
              return (
                <li key={key} className={`rounded-2xl border p-4 ${style.cls}`}>
                  <div className="flex flex-wrap items-center gap-3">
                    <div className="w-16 text-center shrink-0">
                      <div className="text-lg font-extrabold text-ink-900">{formatTime12(d.time)}</div>
                      <div className="text-[11px] text-slate-600">{timeOfDayLabel(d.time).split(" · ")[0]}</div>
                    </div>
                    <div className="flex-1 min-w-[140px]">
                      <p className="text-lg font-bold text-ink-900">{d.name}</p>
                      <p className="text-sm text-slate-600">
                        {[d.dosage, d.instructions].filter(Boolean).join(" · ") || "—"}
                      </p>
                      <p className="text-xs font-semibold mt-1 text-ink-700">{style.label}</p>
                    </div>
                    {actionable && (
                      <div className="flex gap-2 w-full sm:w-auto">
                        <BigButton
                          variant="success"
                          className="flex-1 sm:flex-none"
                          loading={busyKey === key}
                          onClick={() => logDose(d, "taken")}
                        >
                          <Check className="w-5 h-5" /> Le li
                        </BigButton>
                        <BigButton
                          variant="outline"
                          className="px-3"
                          aria-label={`Skip ${d.name}`}
                          disabled={busyKey === key}
                          onClick={() => logDose(d, "skipped")}
                        >
                          <SkipForward className="w-5 h-5" />
                        </BigButton>
                      </div>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <div className="space-y-5">
        <Card title="Is hafte · This week" icon={TrendingUp}>
          {adherence.percent === null ? (
            <p className="text-slate-600">Dawai ka record shuru hote hi yahan dikhega.</p>
          ) : (
            <div>
              <p className="text-5xl font-extrabold text-ink-900">
                {adherence.percent}
                <span className="text-2xl">%</span>
              </p>
              <p className="text-slate-600 mt-1">
                doses taken on time ({adherence.taken} of {adherence.total}, last 7 days)
              </p>
              <div className="mt-4 flex items-end gap-1.5 h-12" aria-hidden="true">
                {adherence.daily.map((day) => {
                  const pct = day.total ? day.taken / day.total : 0;
                  return (
                    <div key={day.date} className="flex-1 flex flex-col items-center gap-1">
                      <div className="w-full bg-ink-50 rounded-t h-10 flex items-end overflow-hidden">
                        <div
                          className="w-full bg-[#0891B2] rounded-t"
                          style={{ height: `${day.total ? Math.max(pct * 100, 4) : 0}%` }}
                          title={`${day.date}: ${day.taken}/${day.total}`}
                        />
                      </div>
                      <span className="text-[10px] text-slate-500">
                        {new Date(day.date).toLocaleDateString("en-IN", { weekday: "narrow" })}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </Card>

        <Card title="Agla appointment" icon={CalendarClock}>
          {nextAppt ? (
            <div className="space-y-3">
              <div>
                <p className="text-lg font-bold text-ink-900">{nextAppt.doctor_name}</p>
                <p className="text-slate-600">
                  {nextAppt.specialty} · {new Date(nextAppt.date).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short" })}{" "}
                  at {formatTime12(nextAppt.time)}
                </p>
              </div>
              <a
                href={nextAppt.video_room_url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-brand-600 text-white font-semibold hover:bg-brand-700"
              >
                <Video className="w-5 h-5" /> Video call join karein
              </a>
            </div>
          ) : (
            <div className="space-y-3">
              <p className="text-slate-600">Koi appointment nahi hai.</p>
              <Link to="/doctors" className="btn-outline">Doctor dhundhein</Link>
            </div>
          )}
        </Card>

        <Card
          title="Latest vitals"
          icon={Activity}
          action={
            <button type="button" onClick={() => goTo("vitals")} className="text-sm font-semibold text-brand-700 hover:underline">
              Add
            </button>
          }
        >
          {vitals.length === 0 ? (
            <p className="text-slate-600">Saathi ko boliye “Mera BP 130/80 hai” — wo yahan save ho jayega.</p>
          ) : (
            <ul className="divide-y divide-slate-100">
              {vitals.map((v) => (
                <li key={v.kind} className="py-2 flex items-center justify-between gap-2">
                  <span className="text-slate-700">{v.label}</span>
                  <span className="flex items-center gap-2">
                    <strong className="text-ink-900">{v.display}</strong>
                    <StatusBadge status={v.status} />
                  </span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {!checkedIn && (
          <button
            type="button"
            onClick={() => goTo("checkin")}
            className="w-full text-left rounded-2xl border-2 border-dashed border-brand-300 bg-brand-50 p-4 hover:bg-brand-100 transition-colors"
          >
            <span className="flex items-center gap-2 font-bold text-brand-800 text-lg">
              <Smile className="w-6 h-6" /> Aaj aap kaisa mehsoos kar rahe hain?
            </span>
            <span className="text-sm text-brand-700">2 minute ka daily check-in karein →</span>
          </button>
        )}
      </div>
    </div>
  );
}
