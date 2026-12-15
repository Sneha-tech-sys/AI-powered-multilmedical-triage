import { useEffect, useState } from "react";
import { Activity, ClipboardPaste, ExternalLink, FileText, HelpCircle, Languages, Trash2, Upload, Volume2, X } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { speakText } from "../../hooks/useSpeech";
import { useClipboardImage } from "../../hooks/useClipboardImage";
import { BigButton, Card, EmptyState, Field, StatusBadge, inputClass } from "./ui";
import { LabAnalysisView, LabTrends } from "./LabAnalysis";

const TYPES = [
  { key: "report", label: "Lab report" },
  { key: "prescription", label: "Prescription" },
  { key: "discharge", label: "Discharge summary" },
  { key: "imaging", label: "X-ray / Scan" },
  { key: "other", label: "Other" },
];

const LANGUAGES = [
  { key: "English", label: "English", speech: "en-IN" },
  { key: "Hindi", label: "हिंदी", speech: "hi-IN" },
  { key: "Hinglish", label: "Hinglish", speech: "hi-IN" },
];
const LANG_KEY = "medicare_report_language";

function LanguagePicker({ value, onChange, disabled }) {
  return (
    <div role="radiogroup" aria-label="Explanation language" className="inline-flex rounded-full bg-brand-50 p-1 border border-brand-100">
      {LANGUAGES.map((l) => (
        <button
          key={l.key}
          type="button"
          role="radio"
          aria-checked={value === l.key}
          disabled={disabled}
          onClick={() => onChange(l.key)}
          className={`px-3.5 py-1.5 rounded-full text-sm font-semibold transition-all disabled:opacity-60 ${
            value === l.key ? "bg-brand-600 text-white shadow-glow" : "text-brand-700 hover:bg-white"
          }`}
        >
          {l.label}
        </button>
      ))}
    </div>
  );
}

export default function RecordsPanel({ language: initialLanguage = "English" }) {
  const { showToast } = useToast();
  const [language, setLanguageState] = useState(() => {
    try {
      return localStorage.getItem(LANG_KEY) || initialLanguage;
    } catch {
      return initialLanguage;
    }
  });
  const setLanguage = (l) => {
    setLanguageState(l);
    try {
      localStorage.setItem(LANG_KEY, l);
    } catch {
      /* storage unavailable */
    }
  };
  const [explainingId, setExplainingId] = useState(null);
  const [records, setRecords] = useState([]);
  const [file, setFile] = useState(null);
  const [title, setTitle] = useState("");
  const [type, setType] = useState("report");
  const [uploading, setUploading] = useState(false);
  const [openId, setOpenId] = useState(null);
  const [preview, setPreview] = useState("");
  const [trendKey, setTrendKey] = useState(0);

  // Show a thumbnail for images so the patient can see what was pasted/chosen
  useEffect(() => {
    if (!file || !file.type.startsWith("image/")) {
      setPreview("");
      return undefined;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const pasteFromButton = useClipboardImage((img) => {
    setFile(img);
    showToast("Image pasted. Now press Upload.", "success");
  }, !uploading);

  const load = async () => {
    try {
      const res = await api.get("/api/reports");
      setRecords(res.data);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const upload = async (e) => {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", title.trim() || file.name.replace(/\.[^.]+$/, ""));
      fd.append("record_type", type);
      fd.append("language", language);
      const res = await api.post("/api/reports", fd, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 90000,
      });
      showToast("Report saved and explained.", "success");
      setFile(null);
      setTitle("");
      setRecords((r) => [res.data, ...r]);
      setOpenId(res.data.id);
      setTrendKey((k) => k + 1);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setUploading(false);
    }
  };

  const reExplain = async (rec, lang) => {
    setLanguage(lang);
    setExplainingId(rec.id);
    try {
      const res = await api.post(`/api/reports/${rec.id}/explain`, { language: lang }, { timeout: 90000 });
      setRecords((r) => r.map((x) => (x.id === rec.id ? res.data : x)));
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setExplainingId(null);
    }
  };

  const openFile = async (rec) => {
    try {
      const res = await api.get(`/api/reports/${rec.id}/file`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      window.open(url, "_blank", "noopener");
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  const remove = async (rec) => {
    if (!window.confirm(`Delete "${rec.title}"?`)) return;
    try {
      await api.delete(`/api/reports/${rec.id}`);
      setRecords((r) => r.filter((x) => x.id !== rec.id));
      setTrendKey((k) => k + 1);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-5">
    <div className="grid lg:grid-cols-[1fr,1.6fr] gap-5">
      <Card title="Upload a report" icon={Upload}>
        <p className="text-slate-600 mb-4">
          Add a photo or PDF of a blood test, scan report or discharge summary. The AI explains it in simple language, and everything stays private in one place.
        </p>
        <form onSubmit={upload} className="space-y-4">
          <label className="flex flex-col items-center justify-center gap-2 w-full px-5 py-6 rounded-xl border-2 border-dashed border-brand-300 bg-brand-50 text-brand-800 font-semibold cursor-pointer hover:bg-brand-100 text-center">
            {preview ? (
              <img src={preview} alt="Selected report preview" className="max-h-40 rounded-lg border border-brand-200" />
            ) : (
              <Upload className="w-7 h-7" />
            )}
            {file ? file.name : "Choose a photo or PDF (max 10 MB)"}
            <span className="text-xs font-normal text-brand-700">or copy a screenshot and press Ctrl+V</span>
            <input
              type="file"
              accept="image/*,application/pdf"
              className="sr-only"
              onChange={(e) => {
                setFile(e.target.files?.[0] || null);
                e.target.value = "";
              }}
            />
          </label>
          <div className="flex gap-2">
            <BigButton
              variant="outline"
              className="flex-1"
              onClick={() => pasteFromButton().catch((err) => showToast(err.message, "error"))}
            >
              <ClipboardPaste className="w-5 h-5" /> Paste from clipboard
            </BigButton>
            {file && (
              <BigButton variant="ghost" aria-label="Remove selected file" onClick={() => setFile(null)}>
                <X className="w-5 h-5" />
              </BigButton>
            )}
          </div>
          <Field label="Title">
            <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Blood test – Dec 2026" />
          </Field>
          <Field label="Explain in">
            <LanguagePicker value={language} onChange={setLanguage} disabled={uploading} />
          </Field>
          <Field label="Type">
            <select className={inputClass} value={type} onChange={(e) => setType(e.target.value)}>
              {TYPES.map((t) => (
                <option key={t.key} value={t.key}>{t.label}</option>
              ))}
            </select>
          </Field>
          <BigButton type="submit" loading={uploading} disabled={!file} className="w-full">
            {uploading ? "AI is reading…" : "Upload & explain"}
          </BigButton>
        </form>
      </Card>

      <Card title={`My reports (${records.length})`} icon={FileText}>
        {records.length === 0 ? (
          <EmptyState icon={FileText} title="No reports yet" text="Your uploaded reports will appear here." />
        ) : (
          <ul className="space-y-3">
            {records.map((rec) => {
              const open = openId === rec.id;
              const data = rec.ai_data || {};
              return (
                <li key={rec.id} className="rounded-2xl border border-slate-200">
                  <button
                    type="button"
                    onClick={() => setOpenId(open ? null : rec.id)}
                    aria-expanded={open}
                    className="w-full flex items-center gap-3 p-4 text-left"
                  >
                    <FileText className="w-6 h-6 text-brand-600 shrink-0" />
                    <span className="flex-1 min-w-0">
                      <span className="block font-bold text-ink-900 truncate">{rec.title}</span>
                      <span className="block text-sm text-slate-500">
                        {TYPES.find((t) => t.key === rec.record_type)?.label || rec.record_type} ·{" "}
                        {new Date(rec.created_at).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" })}
                      </span>
                    </span>
                    <span className="text-sm font-semibold text-brand-700">{open ? "Close" : "View"}</span>
                  </button>
                  {open && (
                    <div className="px-4 pb-4 space-y-4 border-t border-slate-100 pt-4">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-sm font-semibold text-slate-600 flex items-center gap-1.5">
                          <Languages className="w-4 h-4" /> Explain in:
                        </span>
                        <LanguagePicker
                          value={data.language || "English"}
                          disabled={explainingId === rec.id}
                          onChange={(l) => l !== (data.language || "English") && reExplain(rec, l)}
                        />
                        {explainingId === rec.id && <span className="text-sm text-slate-500">Explaining…</span>}
                      </div>
                      <p className={`text-base leading-relaxed text-ink-800 whitespace-pre-line rounded-2xl p-4 ${
                        data.document_type === "not_medical" ? "bg-amber-50 border border-amber-200" : "bg-brand-50/60"
                      }`}>
                        {rec.ai_summary}
                      </p>

                      {data.lab_analysis && <LabAnalysisView lab={data.lab_analysis} />}

                      {!data.lab_analysis && data.key_values?.length > 0 && (
                        <table className="w-full text-sm">
                          <caption className="text-left font-semibold text-ink-900 mb-1">Key values</caption>
                          <tbody>
                            {data.key_values.map((kv, i) => (
                              <tr key={i} className="border-b border-slate-100">
                                <td className="py-1.5 text-slate-700">{kv.name}</td>
                                <td className="py-1.5 font-bold text-ink-900">{kv.value}</td>
                                <td className="py-1.5 text-slate-500 hidden sm:table-cell">{kv.reference}</td>
                                <td className="py-1.5">
                                  {["normal", "high", "low"].includes(kv.status) && <StatusBadge status={kv.status} />}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      )}

                      {data.questions_for_doctor?.length > 0 && (
                        <div className="rounded-xl bg-amber-50 border border-amber-200 p-3">
                          <p className="font-semibold text-amber-900 flex items-center gap-1.5 mb-1">
                            <HelpCircle className="w-4 h-4" /> Questions to ask your doctor
                          </p>
                          <ul className="list-disc pl-5 text-sm text-amber-900 space-y-0.5">
                            {data.questions_for_doctor.map((q, i) => <li key={i}>{q}</li>)}
                          </ul>
                        </div>
                      )}

                      <div className="flex flex-wrap gap-2">
                        <BigButton
                          variant="outline"
                          onClick={() =>
                            speakText(rec.ai_summary, { lang: LANGUAGES.find((l) => l.key === (data.language || "English"))?.speech })
                          }
                        >
                          <Volume2 className="w-5 h-5" /> Listen
                        </BigButton>
                        <BigButton variant="outline" onClick={() => openFile(rec)}>
                          <ExternalLink className="w-5 h-5" /> Open file
                        </BigButton>
                        <BigButton variant="ghost" className="text-red-600" onClick={() => remove(rec)}>
                          <Trash2 className="w-5 h-5" /> Delete
                        </BigButton>
                      </div>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Card>
    </div>
    <Card title="Lab trends" icon={Activity}>
      <LabTrends refreshKey={trendKey} />
    </Card>
    </div>
  );
}
