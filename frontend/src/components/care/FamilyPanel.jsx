import { useEffect, useState } from "react";
import { Bell, Copy, MessageCircle, RefreshCw, Send, Sparkles, Trash2, UserPlus, Users } from "lucide-react";
import api, { extractErrorMessage } from "../../services/api";
import { useToast } from "../../context/ToastContext";
import { BigButton, Card, EmptyState, Field, inputClass } from "./ui";

const RELATIONS = ["Son", "Daughter", "Spouse", "Grandchild", "Sibling", "Caregiver", "Neighbour", "Other"];

function familyLink(token) {
  return `${window.location.origin}/family/${token}`;
}

export default function FamilyPanel({ language }) {
  const { showToast } = useToast();
  const [contacts, setContacts] = useState([]);
  const [notes, setNotes] = useState([]);
  const [form, setForm] = useState({ name: "", relation: "Son", phone: "", is_emergency: true });
  const [saving, setSaving] = useState(false);
  const [summary, setSummary] = useState("");
  const [summaryBusy, setSummaryBusy] = useState(false);

  const load = async () => {
    try {
      const [c, n] = await Promise.all([api.get("/api/care/contacts"), api.get("/api/care/notifications")]);
      setContacts(c.data);
      setNotes(n.data);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const add = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await api.post("/api/care/contacts", form);
      showToast(`${form.name} jud gaye ✓ — unhe family link bhejiye`, "success");
      setForm({ name: "", relation: "Son", phone: "", is_emergency: true });
      await load();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setSaving(false);
    }
  };

  const copy = async (c) => {
    try {
      await navigator.clipboard.writeText(familyLink(c.share_token));
      showToast("Link copy ho gaya ✓", "success");
    } catch {
      showToast(familyLink(c.share_token), "info", 10000);
    }
  };

  const whatsapp = (c) => {
    const text = `Namaste ${c.name}! Is private link se aap meri dawai, BP/sugar aur appointments dekh sakte hain (MediCare AI): ${familyLink(c.share_token)}`;
    const phone = c.phone.replace(/[^\d]/g, "");
    window.open(`https://wa.me/${phone}?text=${encodeURIComponent(text)}`, "_blank", "noopener");
  };

  const rotate = async (c) => {
    if (!window.confirm(`${c.name} ka purana link band ho jayega. Naya link banayein?`)) return;
    try {
      await api.post(`/api/care/contacts/${c.id}/rotate-link`);
      showToast("Naya link ban gaya. Purana ab kaam nahi karega.", "success");
      await load();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  const remove = async (c) => {
    if (!window.confirm(`${c.name} ko hata dein? Unka link bhi band ho jayega.`)) return;
    try {
      await api.delete(`/api/care/contacts/${c.id}`);
      await load();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    }
  };

  const preview = async () => {
    setSummaryBusy(true);
    try {
      const res = await api.get("/api/care/summary", { params: { language } });
      setSummary(res.data.summary);
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setSummaryBusy(false);
    }
  };

  const send = async () => {
    setSummaryBusy(true);
    try {
      const res = await api.post("/api/care/summary/send", { language });
      setSummary(res.data.summary);
      showToast(
        res.data.sent_to ? `Update ${res.data.sent_to} family members ko bheja ✓` : "Pehle family member jodiye.",
        res.data.sent_to ? "success" : "error"
      );
      await load();
    } catch (err) {
      showToast(extractErrorMessage(err), "error");
    } finally {
      setSummaryBusy(false);
    }
  };

  return (
    <div className="grid lg:grid-cols-2 gap-5">
      <div className="space-y-5">
        <Card title={`Mera parivaar (${contacts.length})`} icon={Users}>
          {contacts.length === 0 ? (
            <EmptyState
              icon={Users}
              title="Abhi koi family member nahi"
              text="Beta/beti ko jodiye — SOS, chhooti dawai aur critical BP/sugar par unhe alert jayega, aur wo aapka health dashboard dekh sakenge."
            />
          ) : (
            <ul className="space-y-3">
              {contacts.map((c) => (
                <li key={c.id} className="rounded-2xl border border-slate-200 p-4">
                  <div className="flex items-start gap-3">
                    <span className="w-11 h-11 rounded-full bg-brand-600 text-white grid place-items-center font-bold text-lg shrink-0">
                      {c.name.charAt(0).toUpperCase()}
                    </span>
                    <div className="flex-1 min-w-0">
                      <p className="font-bold text-ink-900 text-lg">{c.name}</p>
                      <p className="text-sm text-slate-600">
                        {c.relation} · {c.phone} {c.is_emergency && <span className="text-red-700 font-semibold">· SOS contact</span>}
                      </p>
                    </div>
                    <button type="button" onClick={() => remove(c)} aria-label={`Remove ${c.name}`} className="p-2 rounded-xl text-red-600 hover:bg-red-50">
                      <Trash2 className="w-5 h-5" />
                    </button>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-2">
                    <button type="button" onClick={() => whatsapp(c)} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700">
                      <MessageCircle className="w-4 h-4" /> WhatsApp par link bhejein
                    </button>
                    <button type="button" onClick={() => copy(c)} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-sm font-semibold hover:border-brand-600">
                      <Copy className="w-4 h-4" /> Copy link
                    </button>
                    <button type="button" onClick={() => rotate(c)} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-sm font-semibold hover:border-brand-600">
                      <RefreshCw className="w-4 h-4" /> New link
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Family member jodein" icon={UserPlus}>
          <form onSubmit={add} className="space-y-4">
            <div className="grid sm:grid-cols-2 gap-4">
              <Field label="Naam · Name">
                <input className={inputClass} required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Rahul" />
              </Field>
              <Field label="Rishta · Relation">
                <select className={inputClass} value={form.relation} onChange={(e) => setForm({ ...form, relation: e.target.value })}>
                  {RELATIONS.map((r) => <option key={r}>{r}</option>)}
                </select>
              </Field>
            </div>
            <Field label="Mobile (with country code)" hint="WhatsApp/SMS alerts isi number par jayenge.">
              <input className={inputClass} required type="tel" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="+91 98xxxxxxxx" />
            </Field>
            <label className="flex items-center gap-3 text-base">
              <input type="checkbox" className="w-5 h-5 accent-red-600" checked={form.is_emergency} onChange={(e) => setForm({ ...form, is_emergency: e.target.checked })} />
              SOS / emergency alerts bhi bhejein
            </label>
            <BigButton type="submit" loading={saving} className="w-full">
              <UserPlus className="w-5 h-5" /> Jodein
            </BigButton>
          </form>
        </Card>
      </div>

      <div className="space-y-5">
        <Card title="AI daily update" icon={Sparkles}>
          <p className="text-slate-600 mb-4">AI aaj ki dawai, vitals, mood aur appointments ka chhota sa update banati hai — parivaar ko bhejne ke liye.</p>
          {summary && (
            <div className="mb-4 rounded-xl bg-ink-50 border border-slate-200 p-4 text-ink-800 whitespace-pre-line">{summary}</div>
          )}
          <div className="flex flex-wrap gap-2">
            <BigButton variant="outline" loading={summaryBusy} onClick={preview}>
              <Sparkles className="w-5 h-5" /> Preview
            </BigButton>
            <BigButton loading={summaryBusy} onClick={send} disabled={contacts.length === 0}>
              <Send className="w-5 h-5" /> Parivaar ko bhejein
            </BigButton>
          </div>
        </Card>

        <Card title="Bheje gaye alerts" icon={Bell}>
          {notes.length === 0 ? (
            <p className="text-slate-600">Abhi tak koi alert nahi gaya.</p>
          ) : (
            <ul className="space-y-2 max-h-96 overflow-y-auto">
              {notes.map((n) => (
                <li key={n.id} className="rounded-xl border border-slate-100 p-3 text-sm">
                  <p className="text-ink-800 line-clamp-3">{n.message}</p>
                  <p className="text-xs text-slate-500 mt-1">
                    {n.kind.replace(/_/g, " ")} · {n.status.replace(/_/g, " ")} ·{" "}
                    {new Date(n.created_at).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}
