import { useEffect, useState } from "react";
import { Activity, ClipboardPaste, ExternalLink, FileText, HelpCircle, Trash2, Upload, Volume2, X } from "lucide-react";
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

export default function RecordsPanel({ language }) {
  const { showToast } = useToast();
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
    showToast("Image paste ho gayi ✓ — ab Upload dabaiye", "success");
  }, !uploading);

  const load = async () => {
    try {
      const res = await api.get("/api/care/records");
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
      const res = await api.post("/api/care/records", fd, {
        headers: { "Content-Type": "multipart/form-data" },
        timeout: 90000,
      });
      showToast("Report save ho gayi — AI ne samjha diya ✓", "success");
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

  const openFile = async (rec) => {
    try {
      const res = await api.get(`/api/care/records/${rec.id}/file`, { responseType: "blob" });
      const url = URL.createObjectURL(res.data);
      window.open(url, "_blank", "noopener");
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  const remove = async (rec) => {
    if (!window.confirm(`"${rec.title}" delete karein?`)) return;
    try {
      await api.delete(`/api/care/records/${rec.id}`);
      setRecords((r) => r.filter((x) => x.id !== rec.id));
      setTrendKey((k) => k + 1);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  return (
    <div className="space-y-5">
    <div className="grid lg:grid-cols-[1fr,1.6fr] gap-5">
      <Card title="Report upload karein" icon={Upload}>
        <p className="text-slate-600 mb-4">
          Blood test, X-ray report ya discharge paper ki photo/PDF daaliye. AI use aasaan bhasha me samjhayegi — aur sab ek jagah surakshit rahega.
        </p>
        <form onSubmit={upload} className="space-y-4">
          <label className="flex flex-col items-center justify-center gap-2 w-full px-5 py-6 rounded-xl border-2 border-dashed border-brand-300 bg-brand-50 text-brand-800 font-semibold cursor-pointer hover:bg-brand-100 text-center">
            {preview ? (
              <img src={preview} alt="Selected report preview" className="max-h-40 rounded-lg border border-brand-200" />
            ) : (
              <Upload className="w-7 h-7" />
            )}
            {file ? file.name : "Photo / PDF chunein (max 10 MB)"}
            <span className="text-xs font-normal text-brand-700">ya screenshot copy karke Ctrl+V dabaiye</span>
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
              <ClipboardPaste className="w-5 h-5" /> Clipboard se paste
            </BigButton>
            {file && (
              <BigButton variant="ghost" aria-label="Remove selected file" onClick={() => setFile(null)}>
                <X className="w-5 h-5" />
              </BigButton>
            )}
          </div>
          <Field label="Naam · Title">
            <input className={inputClass} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Blood test – Dec 2026" />
          </Field>
          <Field label="Prakar · Type">
            <select className={inputClass} value={type} onChange={(e) => setType(e.target.value)}>
              {TYPES.map((t) => (
                <option key={t.key} value={t.key}>{t.label}</option>
              ))}
            </select>
          </Field>
          <BigButton type="submit" loading={uploading} disabled={!file} className="w-full">
            {uploading ? "AI padh rahi hai…" : "Upload & samjhayein"}
          </BigButton>
        </form>
      </Card>

      <Card title={`Meri reports (${records.length})`} icon={FileText}>
        {records.length === 0 ? (
          <EmptyState icon={FileText} title="Abhi koi report nahi" text="Upload karte hi yahan dikhegi." />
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
                    <span className="text-sm font-semibold text-brand-700">{open ? "Band karein" : "Samjhein"}</span>
                  </button>
                  {open && (
                    <div className="px-4 pb-4 space-y-4 border-t border-slate-100 pt-4">
                      <p className="text-base leading-relaxed text-ink-800 whitespace-pre-line">{rec.ai_summary}</p>

                      {data.lab_analysis && <LabAnalysisView lab={data.lab_analysis} />}

                      {!data.lab_analysis && data.key_values?.length > 0 && (
                        <table className="w-full text-sm">
                          <caption className="text-left font-semibold text-ink-900 mb-1">Mukhya values</caption>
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
                            <HelpCircle className="w-4 h-4" /> Doctor se ye poochiye
                          </p>
                          <ul className="list-disc pl-5 text-sm text-amber-900 space-y-0.5">
                            {data.questions_for_doctor.map((q, i) => <li key={i}>{q}</li>)}
                          </ul>
                        </div>
                      )}

                      <div className="flex flex-wrap gap-2">
                        <BigButton variant="outline" onClick={() => speakText(rec.ai_summary)}>
                          <Volume2 className="w-5 h-5" /> Suniye
                        </BigButton>
                        <BigButton variant="outline" onClick={() => openFile(rec)}>
                          <ExternalLink className="w-5 h-5" /> File dekhein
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
    <Card title="Lab trends · Samay ke saath badlav" icon={Activity}>
      <LabTrends refreshKey={trendKey} />
    </Card>
    </div>
  );
}
