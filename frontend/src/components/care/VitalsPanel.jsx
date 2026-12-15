import { useEffect, useMemo, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, HeartPulse, Trash2 } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { useSeniorMode } from "../../context/SeniorModeContext";
import { useSpeechRecognition } from "../../hooks/useSpeech";
import MicButton from "../MicButton";
import { BigButton, Card, EmptyState, Field, StatusBadge, inputClass } from "./ui";

// Validated with the dataviz palette checker (light surface): all checks pass.
const SERIES_1 = "#0891B2";
const SERIES_2 = "#C2410C";

const KINDS = {
  bp: { label: "BP · Blood Pressure", unit: "mmHg", normal: [90, 140], two: true, placeholder: ["130", "85"] },
  sugar: { label: "Sugar · Blood Sugar", unit: "mg/dL", normal: [70, 180], placeholder: ["120"] },
  pulse: { label: "Pulse · Dhadkan", unit: "bpm", normal: [55, 100], placeholder: ["72"] },
  spo2: { label: "Oxygen · SpO2", unit: "%", normal: [95, 100], placeholder: ["97"] },
  weight: { label: "Weight · Vajan", unit: "kg", placeholder: ["65"] },
  temperature: { label: "Temperature · Bukhar", unit: "°F", normal: [97, 99.5], placeholder: ["98.6"] },
};

function fmtDate(iso) {
  return new Date(iso).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

function ChartTooltip({ active, payload, kind }) {
  if (!active || !payload?.length) return null;
  const p = payload[0].payload;
  return (
    <div className="rounded-xl bg-white border border-slate-200 shadow-lift px-3 py-2 text-sm">
      <p className="text-slate-500">{fmtDate(p.recorded_at)}</p>
      <p className="font-bold text-ink-900">
        {kind === "bp" ? `${p.value}/${p.value2}` : p.value} {KINDS[kind].unit}
      </p>
      <StatusBadge status={p.status} />
    </div>
  );
}

export default function VitalsPanel({ onChanged }) {
  const { showToast } = useToast();
  const { speechLang } = useSeniorMode();
  const [kind, setKind] = useState("bp");
  const [v1, setV1] = useState("");
  const [v2, setV2] = useState("");
  const [readings, setReadings] = useState([]);
  const [saving, setSaving] = useState(false);
  const [heard, setHeard] = useState("");

  const load = async () => {
    try {
      const res = await api.get("/api/care/vitals", { params: { days: 90 } });
      setReadings(res.data);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const speech = useSpeechRecognition({
    lang: speechLang,
    onResult: async (text) => {
      setHeard(text);
      try {
        const res = await api.post("/api/care/vitals/parse", { text, save: true });
        if (res.data.saved.length === 0) {
          showToast("Samajh nahi aaya. Aise boliye: “BP 130 by 85” ya “sugar 140”.", "error");
          return;
        }
        showToast(`${res.data.saved.length} reading save ho gayi ✓`, "success");
        setKind(res.data.saved[0].kind);
        await load();
        onChanged();
      } catch (err) {
        showToast(extractErrorMessage(err), "error");
      }
    },
  });

  const submit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const res = await api.post("/api/care/vitals", {
        kind,
        value: Number(v1),
        value2: KINDS[kind].two ? Number(v2) : null,
      });
      const st = res.data.status;
      showToast(
        st === "critical"
          ? "⚠ Ye reading critical hai — parivaar ko alert bheja gaya. Zarurat ho to 108 call karein."
          : `Saved ✓ (${st})`,
        st === "critical" ? "error" : "success",
        st === "critical" ? 8000 : 4000
      );
      setV1("");
      setV2("");
      await load();
      onChanged();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  };

  const remove = async (id) => {
    try {
      await api.delete(`/api/care/vitals/${id}`);
      await load();
      onChanged();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  const series = useMemo(
    () => readings.filter((r) => r.kind === kind).map((r) => ({ ...r, t: new Date(r.recorded_at).getTime() })),
    [readings, kind]
  );
  const cfg = KINDS[kind];
  const last = series[series.length - 1];

  return (
    <div className="grid lg:grid-cols-[1fr,1.5fr] gap-5">
      <div className="space-y-5">
        <Card title="Bolkar likhwaiye · Say it" icon={HeartPulse}>
          <div className="flex items-center gap-4">
            <MicButton listening={speech.listening} supported={speech.supported} onClick={speech.toggle} />
            <p className="text-slate-700">
              {speech.listening
                ? speech.interim || "Boliye…"
                : "Mic dabaiye aur boliye: “Mera BP 130 by 85 hai aur sugar 140”"}
            </p>
          </div>
          {heard && !speech.listening && <p className="text-sm text-slate-500 mt-2">Suna: “{heard}”</p>}
          {speech.error && <p className="text-sm text-amber-700 mt-2">{speech.error}</p>}
        </Card>

        <Card title="Reading jodein · Add reading" icon={Activity}>
          <form onSubmit={submit} className="space-y-4">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2" role="radiogroup" aria-label="Vital type">
              {Object.entries(KINDS).map(([k, c]) => (
                <button
                  key={k}
                  type="button"
                  role="radio"
                  aria-checked={kind === k}
                  onClick={() => setKind(k)}
                  className={`px-3 py-2.5 rounded-xl border-2 text-sm font-semibold ${
                    kind === k ? "bg-brand-600 border-brand-600 text-white" : "border-slate-200 text-ink-800 hover:border-brand-600"
                  }`}
                >
                  {c.label.split(" · ")[0]}
                </button>
              ))}
            </div>
            <div className={`grid gap-3 ${cfg.two ? "grid-cols-2" : "grid-cols-1"}`}>
              <Field label={cfg.two ? "Upar wala (Systolic)" : `${cfg.label} (${cfg.unit})`}>
                <input
                  type="number"
                  step="0.1"
                  inputMode="decimal"
                  required
                  className={`${inputClass} text-2xl font-bold`}
                  value={v1}
                  onChange={(e) => setV1(e.target.value)}
                  placeholder={cfg.placeholder[0]}
                />
              </Field>
              {cfg.two && (
                <Field label="Neeche wala (Diastolic)">
                  <input
                    type="number"
                    inputMode="numeric"
                    required
                    className={`${inputClass} text-2xl font-bold`}
                    value={v2}
                    onChange={(e) => setV2(e.target.value)}
                    placeholder={cfg.placeholder[1]}
                  />
                </Field>
              )}
            </div>
            <BigButton type="submit" loading={saving} className="w-full">
              Save karein
            </BigButton>
          </form>
        </Card>
      </div>

      <Card
        title={`${cfg.label} — last 90 days`}
        icon={Activity}
        action={last && <StatusBadge status={last.status} />}
      >
        {series.length === 0 ? (
          <EmptyState icon={Activity} title="Abhi koi reading nahi" text="Pehli reading add karte hi graph yahan dikhega." />
        ) : (
          <>
            {cfg.two && (
              <div className="flex gap-4 text-sm text-ink-700 mb-2" aria-label="Legend">
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-3 h-0.5 rounded" style={{ background: SERIES_1 }} /> Systolic (upar)
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <span className="w-3 h-0.5 rounded" style={{ background: SERIES_2 }} /> Diastolic (neeche)
                </span>
              </div>
            )}
            <div className="h-64" role="img" aria-label={`${cfg.label} trend chart. Readings are listed in the table below.`}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={series} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
                  <CartesianGrid stroke="#E6ECF2" vertical={false} />
                  {cfg.normal && (
                    <ReferenceArea y1={cfg.normal[0]} y2={cfg.normal[1]} fill="#64748B" fillOpacity={0.06} ifOverflow="extendDomain" />
                  )}
                  <XAxis
                    dataKey="t"
                    type="number"
                    scale="time"
                    domain={["dataMin", "dataMax"]}
                    tickFormatter={(t) => new Date(t).toLocaleDateString("en-IN", { day: "numeric", month: "short" })}
                    tick={{ fontSize: 12, fill: "#3B4F66" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis tick={{ fontSize: 12, fill: "#3B4F66" }} axisLine={false} tickLine={false} domain={["auto", "auto"]} />
                  <Tooltip content={<ChartTooltip kind={kind} />} cursor={{ stroke: "#94A3B8", strokeWidth: 1 }} />
                  <Line
                    type="monotone"
                    dataKey="value"
                    stroke={SERIES_1}
                    strokeWidth={2}
                    dot={{ r: 4, fill: SERIES_1, stroke: "#fff", strokeWidth: 2 }}
                    activeDot={{ r: 6, stroke: "#fff", strokeWidth: 2 }}
                    isAnimationActive={false}
                  />
                  {cfg.two && (
                    <Line
                      type="monotone"
                      dataKey="value2"
                      stroke={SERIES_2}
                      strokeWidth={2}
                      dot={{ r: 4, fill: SERIES_2, stroke: "#fff", strokeWidth: 2 }}
                      activeDot={{ r: 6, stroke: "#fff", strokeWidth: 2 }}
                      isAnimationActive={false}
                    />
                  )}
                </LineChart>
              </ResponsiveContainer>
            </div>
            {cfg.normal && (
              <p className="text-xs text-slate-500 mt-1">
                Shaded band = typical healthy {kind === "bp" ? "systolic (upar wala) " : ""}range. Aapke doctor ka target alag ho sakta hai.
              </p>
            )}

            <table className="w-full mt-4 text-sm">
              <caption className="sr-only">{cfg.label} readings</caption>
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-100">
                  <th className="py-2 font-semibold">When</th>
                  <th className="py-2 font-semibold">Reading</th>
                  <th className="py-2 font-semibold">Status</th>
                  <th className="py-2" />
                </tr>
              </thead>
              <tbody>
                {[...series].reverse().slice(0, 10).map((r) => (
                  <tr key={r.id} className="border-b border-slate-50">
                    <td className="py-2 text-slate-700">{fmtDate(r.recorded_at)}</td>
                    <td className="py-2 font-bold text-ink-900">
                      {kind === "bp" ? `${r.value}/${r.value2}` : r.value} {r.unit}
                      {r.source === "voice" && <span className="ml-1 text-xs font-normal text-slate-500">🎙</span>}
                    </td>
                    <td className="py-2"><StatusBadge status={r.status} /></td>
                    <td className="py-2 text-right">
                      <button type="button" onClick={() => remove(r.id)} aria-label="Delete reading" className="p-1.5 rounded-lg text-slate-500 hover:text-red-600 hover:bg-red-50">
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </Card>
    </div>
  );
}
