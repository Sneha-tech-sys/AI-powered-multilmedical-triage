import { useEffect, useState } from "react";
import { Camera, ClipboardPaste, Pause, Pill, Play, Plus, Trash2, X } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { useClipboardImage } from "../../hooks/useClipboardImage";
import { BigButton, Card, EmptyState, Field, formatTime12, inputClass } from "./ui";

const PRESETS = [
  { label: "Subah", time: "08:00" },
  { label: "Dopahar", time: "14:00" },
  { label: "Shaam", time: "18:00" },
  { label: "Raat", time: "21:00" },
];

const emptyForm = { name: "", dosage: "", instructions: "", times: ["08:00"], end_date: "" };

export default function MedicinesPanel({ onChanged }) {
  const { showToast } = useToast();
  const [meds, setMeds] = useState([]);
  const [form, setForm] = useState(emptyForm);
  const [customTime, setCustomTime] = useState("");
  const [saving, setSaving] = useState(false);
  const [scanning, setScanning] = useState(false);
  const [scanned, setScanned] = useState(null);

  const load = async () => {
    try {
      const res = await api.get("/api/care/medications");
      setMeds(res.data);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleTime = (t) =>
    setForm((f) => ({
      ...f,
      times: f.times.includes(t) ? f.times.filter((x) => x !== t) : [...f.times, t].sort(),
    }));

  const save = async (payload) => {
    await api.post("/api/care/medications", {
      ...payload,
      dosage: payload.dosage || null,
      instructions: payload.instructions || null,
      end_date: payload.end_date || null,
    });
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!form.name.trim() || form.times.length === 0) {
      showToast("Dawai ka naam aur kam se kam ek samay chunein.", "error");
      return;
    }
    setSaving(true);
    try {
      await save(form);
      showToast(`${form.name} added — reminders on ✓`, "success");
      setForm(emptyForm);
      await load();
      onChanged();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  };

  const scan = async (file) => {
    if (!file) return;
    setScanning(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api.post("/api/care/medications/scan", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      setScanned(res.data.medicines.map((m) => ({ ...m, include: true })));
      showToast(res.data.note, res.data.medicines.length ? "info" : "error");
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setScanning(false);
    }
  };

  const pasteFromButton = useClipboardImage((img) => scan(img), !scanning);

  const saveScanned = async () => {
    const chosen = scanned.filter((m) => m.include);
    setSaving(true);
    try {
      for (const m of chosen) {
        const end = m.duration_days
          ? new Date(Date.now() + m.duration_days * 86400000).toISOString().slice(0, 10)
          : "";
        await save({ name: m.name, dosage: m.dosage, instructions: m.instructions, times: m.times, end_date: end });
      }
      showToast(`${chosen.length} medicines added ✓`, "success");
      setScanned(null);
      await load();
      onChanged();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  };

  const toggleActive = async (m) => {
    try {
      await api.put(`/api/care/medications/${m.id}`, {
        name: m.name,
        dosage: m.dosage,
        instructions: m.instructions,
        times: m.times,
        start_date: m.start_date,
        end_date: m.end_date,
        active: !m.active,
      });
      await load();
      onChanged();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  const remove = async (m) => {
    if (!window.confirm(`${m.name} ko hata dein?`)) return;
    try {
      await api.delete(`/api/care/medications/${m.id}`);
      await load();
      onChanged();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  return (
    <div className="grid lg:grid-cols-2 gap-5">
      <div className="space-y-5">
        <Card title="Parchi scan karein · Scan prescription" icon={Camera}>
          <p className="text-slate-600 mb-4">
            Doctor ki parchi ki photo lijiye — AI dawaiyan aur timing padh kar list bana degi. Save karne se pehle zaroor check karein.
          </p>
          <label className="flex items-center justify-center gap-2 w-full px-5 py-4 rounded-xl border-2 border-dashed border-brand-300 bg-brand-50 text-brand-800 font-semibold cursor-pointer hover:bg-brand-100">
            <Camera className="w-6 h-6" />
            {scanning ? "Padh rahi hoon…" : "Photo / PDF chunein"}
            <input
              type="file"
              accept="image/*,application/pdf"
              capture="environment"
              className="sr-only"
              disabled={scanning}
              onChange={(e) => {
                scan(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </label>
          <BigButton
            variant="outline"
            className="w-full mt-2"
            disabled={scanning}
            onClick={() => pasteFromButton().catch((err) => showToast(err.message, "error"))}
          >
            <ClipboardPaste className="w-5 h-5" /> Clipboard se paste (ya Ctrl+V)
          </BigButton>

          {scanned && scanned.length > 0 && (
            <div className="mt-4 space-y-2">
              <p className="font-semibold text-ink-900">Ye dawaiyan mili — check karein:</p>
              {scanned.map((m, i) => (
                <label key={i} className="flex items-start gap-3 p-3 rounded-xl border border-slate-200">
                  <input
                    type="checkbox"
                    className="mt-1 w-5 h-5 accent-brand-600"
                    checked={m.include}
                    onChange={() =>
                      setScanned((s) => s.map((x, j) => (j === i ? { ...x, include: !x.include } : x)))
                    }
                  />
                  <span>
                    <span className="block font-bold text-ink-900">{m.name}</span>
                    <span className="block text-sm text-slate-600">
                      {[m.dosage, m.instructions].filter(Boolean).join(" · ")}
                    </span>
                    <span className="block text-sm text-brand-700">
                      {m.times.map(formatTime12).join(", ")}
                      {m.duration_days ? ` · ${m.duration_days} days` : ""}
                    </span>
                  </span>
                </label>
              ))}
              <div className="flex gap-2">
                <BigButton loading={saving} onClick={saveScanned} className="flex-1">
                  Selected save karein
                </BigButton>
                <BigButton variant="outline" onClick={() => setScanned(null)}>
                  Cancel
                </BigButton>
              </div>
            </div>
          )}
        </Card>

        <Card title="Nayi dawai · Add medicine" icon={Plus}>
          <form onSubmit={submit} className="space-y-4">
            <Field label="Dawai ka naam · Medicine name">
              <input
                className={inputClass}
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="e.g. Amlodipine"
                required
              />
            </Field>
            <div className="grid sm:grid-cols-2 gap-4">
              <Field label="Matra · Dose">
                <input
                  className={inputClass}
                  value={form.dosage}
                  onChange={(e) => setForm({ ...form, dosage: e.target.value })}
                  placeholder="e.g. 5 mg, 1 goli"
                />
              </Field>
              <Field label="Kaise leni hai">
                <input
                  className={inputClass}
                  value={form.instructions}
                  onChange={(e) => setForm({ ...form, instructions: e.target.value })}
                  placeholder="e.g. khane ke baad"
                />
              </Field>
            </div>
            <Field label="Kab leni hai · Times">
              <div className="flex flex-wrap gap-2">
                {PRESETS.map((p) => (
                  <button
                    key={p.time}
                    type="button"
                    onClick={() => toggleTime(p.time)}
                    aria-pressed={form.times.includes(p.time)}
                    className={`px-4 py-2.5 rounded-xl border-2 font-semibold ${
                      form.times.includes(p.time)
                        ? "bg-brand-600 border-brand-600 text-white"
                        : "border-slate-200 text-ink-800 hover:border-brand-600"
                    }`}
                  >
                    {p.label} · {formatTime12(p.time)}
                  </button>
                ))}
              </div>
              <div className="flex flex-wrap gap-2 mt-3 items-center">
                {form.times
                  .filter((t) => !PRESETS.some((p) => p.time === t))
                  .map((t) => (
                    <span key={t} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-brand-50 text-brand-800 font-semibold">
                      {formatTime12(t)}
                      <button type="button" aria-label={`Remove ${t}`} onClick={() => toggleTime(t)}>
                        <X className="w-4 h-4" />
                      </button>
                    </span>
                  ))}
                <input
                  type="time"
                  value={customTime}
                  onChange={(e) => setCustomTime(e.target.value)}
                  className="px-3 py-2 rounded-xl border border-slate-300"
                  aria-label="Custom time"
                />
                <button
                  type="button"
                  className="btn-outline"
                  onClick={() => {
                    if (customTime && !form.times.includes(customTime)) toggleTime(customTime);
                    setCustomTime("");
                  }}
                >
                  + Time
                </button>
              </div>
            </Field>
            <Field label="Kab tak (optional) · Until" hint="Khali chhodein agar roz leni hai.">
              <input
                type="date"
                className={inputClass}
                value={form.end_date}
                onChange={(e) => setForm({ ...form, end_date: e.target.value })}
              />
            </Field>
            <BigButton type="submit" loading={saving} className="w-full">
              <Plus className="w-5 h-5" /> Dawai jodein
            </BigButton>
          </form>
        </Card>
      </div>

      <Card title={`Meri dawaiyan (${meds.length})`} icon={Pill}>
        {meds.length === 0 ? (
          <EmptyState icon={Pill} title="Abhi koi dawai nahi" text="Left side se add ya scan karein." />
        ) : (
          <ul className="space-y-3">
            {meds.map((m) => (
              <li key={m.id} className={`rounded-2xl border p-4 ${m.active ? "border-slate-200" : "border-dashed border-slate-300 opacity-70"}`}>
                <div className="flex items-start gap-3">
                  <div className="flex-1 min-w-0">
                    <p className="text-lg font-bold text-ink-900">
                      {m.name} {!m.active && <span className="text-xs font-semibold text-slate-500">(paused)</span>}
                    </p>
                    <p className="text-sm text-slate-600">{[m.dosage, m.instructions].filter(Boolean).join(" · ")}</p>
                    <p className="text-sm font-semibold text-brand-700 mt-1">{m.times.map(formatTime12).join(" · ")}</p>
                    {m.end_date && <p className="text-xs text-slate-500">Until {m.end_date}</p>}
                  </div>
                  <button
                    type="button"
                    onClick={() => toggleActive(m)}
                    aria-label={m.active ? `Pause ${m.name}` : `Resume ${m.name}`}
                    className="w-10 h-10 grid place-items-center rounded-xl text-ink-700 hover:bg-ink-50"
                  >
                    {m.active ? <Pause className="w-5 h-5" /> : <Play className="w-5 h-5" />}
                  </button>
                  <button
                    type="button"
                    onClick={() => remove(m)}
                    aria-label={`Delete ${m.name}`}
                    className="w-10 h-10 grid place-items-center rounded-xl text-red-600 hover:bg-red-50"
                  >
                    <Trash2 className="w-5 h-5" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
