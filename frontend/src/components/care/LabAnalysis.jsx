import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ShieldCheck, ShieldQuestion, Stethoscope, TrendingDown, TrendingUp } from "lucide-react";
import { CartesianGrid, Line, LineChart, ReferenceArea, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api, { extractErrorMessage } from "../../services/api";
import { StatusBadge } from "./ui";

const badgeStatus = (s) => (s?.startsWith("critical") ? "critical" : s);

function parseRange(reference) {
  const m = /([\d.]+)\s*-\s*([\d.]+)/.exec(reference || "");
  if (m) return [Number(m[1]), Number(m[2])];
  const lt = /<\s*([\d.]+)/.exec(reference || "");
  if (lt) return [0, Number(lt[1])];
  const gt = />\s*([\d.]+)/.exec(reference || "");
  if (gt) return [Number(gt[1]), undefined];
  return [undefined, undefined];
}

const fmt = (v) => (v >= 10000 ? v.toLocaleString("en-IN") : v);

/** Grounded lab analysis for one uploaded report: values, critical alert, hallucination check, specialist. */
export function LabAnalysisView({ lab }) {
  if (!lab) return null;
  const { values = [], unverified = [], critical = [], recommended_specialists = [], grounding_rate } = lab;
  return (
    <div className="space-y-3">
      {critical.length > 0 && (
        <div role="alert" className="rounded-xl bg-red-50 border border-red-200 p-3 text-red-900">
          <p className="font-bold flex items-center gap-1.5">
            <AlertTriangle className="w-5 h-5" /> Critical value — jaldi doctor se baat karein
          </p>
          <p className="text-sm mt-1">{critical.join(" · ")}</p>
        </div>
      )}

      {values.length > 0 && (
        <table className="w-full text-sm">
          <caption className="text-left font-semibold text-ink-900 mb-1">Lab values (reference range se jaanch)</caption>
          <thead className="sr-only">
            <tr><th>Test</th><th>Value</th><th>Reference</th><th>Status</th><th>Source</th></tr>
          </thead>
          <tbody>
            {values.map((v) => (
              <tr key={v.key} className="border-b border-slate-100">
                <td className="py-1.5 text-slate-700">{v.name}</td>
                <td className="py-1.5 font-bold text-ink-900 whitespace-nowrap">{fmt(v.value)} <span className="font-normal text-slate-500">{v.unit}</span></td>
                <td className="py-1.5 text-slate-500 hidden sm:table-cell">{v.reference}</td>
                <td className="py-1.5"><StatusBadge status={badgeStatus(v.status)} /></td>
                <td className="py-1.5 text-right">
                  {v.verified ? (
                    <span title={`Report me mila: "${v.source_line}"`} className="inline-flex items-center gap-1 text-xs text-emerald-700">
                      <ShieldCheck className="w-4 h-4" /> <span className="hidden sm:inline">Verified</span>
                    </span>
                  ) : (
                    <span title="Photo se AI ne padha — ek baar report me match kar lein" className="inline-flex items-center gap-1 text-xs text-slate-500">
                      <ShieldQuestion className="w-4 h-4" /> <span className="hidden sm:inline">AI-read</span>
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {unverified.length > 0 && (
        <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-sm text-slate-700">
          <p className="font-semibold flex items-center gap-1.5">
            <ShieldQuestion className="w-4 h-4" /> Ye values report me nahi mili, isliye dikhayi nahi gayi:
          </p>
          <p className="mt-1">{unverified.map((u) => `${u.name} ${u.value}`).join(" · ")}</p>
          {grounding_rate != null && (
            <p className="text-xs text-slate-500 mt-1">AI grounding: {Math.round(grounding_rate * 100)}% values document se match hui.</p>
          )}
        </div>
      )}

      {recommended_specialists.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-sm font-semibold text-ink-800 flex items-center gap-1.5">
            <Stethoscope className="w-4 h-4 text-brand-600" /> Kisse milein:
          </span>
          {recommended_specialists.map((s) => (
            <Link
              key={s}
              to={`/doctors?specialty=${encodeURIComponent(s)}`}
              className="px-3 py-1.5 rounded-full bg-brand-50 border border-brand-200 text-brand-800 text-sm font-semibold hover:bg-brand-100"
            >
              {s} book karein →
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

/** Trend charts for lab tests that appear in more than one report. */
export function LabTrends({ refreshKey }) {
  const [tests, setTests] = useState([]);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get("/api/care/labs/trends")
      .then((res) => {
        setTests(res.data.tests || []);
        setSelected((cur) => cur || res.data.tests?.[0]?.key || null);
      })
      .catch((err) => setError(extractErrorMessage(err)));
  }, [refreshKey]);

  if (error) return <p className="text-sm text-red-700">{error}</p>;
  if (tests.length === 0) return <p className="text-sm text-slate-500">Lab report upload karte hi yahan values ka trend dikhega.</p>;

  const test = tests.find((t) => t.key === selected) || tests[0];
  const [lo, hi] = parseRange(test.reference);
  const data = test.points.map((p) => ({
    ...p,
    label: new Date(p.date).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "2-digit" }),
  }));
  const Delta = test.change > 0 ? TrendingUp : TrendingDown;

  return (
    <div>
      <div className="flex flex-wrap gap-2 mb-3" role="tablist" aria-label="Lab test">
        {tests.map((t) => (
          <button
            key={t.key}
            role="tab"
            aria-selected={t.key === test.key}
            onClick={() => setSelected(t.key)}
            className={`px-3 py-1.5 rounded-full border text-sm font-semibold ${
              t.key === test.key ? "bg-brand-600 border-brand-600 text-white" : "bg-white border-slate-200 text-ink-800 hover:border-brand-600"
            }`}
          >
            {t.name} <span className="opacity-70">({t.points.length})</span>
          </button>
        ))}
      </div>
      <div className="flex items-center justify-between text-sm mb-2">
        <span className="text-slate-600">Normal: {test.reference}</span>
        {test.change != null && test.change !== 0 && (
          <span className="flex items-center gap-1 font-semibold text-ink-800">
            <Delta className="w-4 h-4" /> {test.change > 0 ? "+" : ""}{fmt(test.change)} {test.unit} pichhli report se
          </span>
        )}
      </div>
      <div className="h-56" aria-label={`${test.name} trend chart`}>
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -8 }}>
            <CartesianGrid stroke="#e2e8f0" strokeDasharray="3 3" />
            {lo != null && <ReferenceArea y1={lo} y2={hi} fill="#10b981" fillOpacity={0.08} ifOverflow="extendDomain" />}
            <XAxis dataKey="label" tick={{ fontSize: 12 }} />
            <YAxis tick={{ fontSize: 12 }} domain={["auto", "auto"]} />
            <Tooltip formatter={(v) => [`${fmt(v)} ${test.unit}`, test.name]} />
            <Line type="monotone" dataKey="value" stroke="#e11d6c" strokeWidth={2.5} dot={{ r: 4 }} activeDot={{ r: 6 }} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-slate-500 mt-2">Hara band = normal range. Ye sirf samajhne ke liye hai, diagnosis nahi.</p>
    </div>
  );
}
