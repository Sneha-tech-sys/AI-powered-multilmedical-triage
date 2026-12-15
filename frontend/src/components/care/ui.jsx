import { AlertTriangle, CheckCircle2, CircleAlert, Loader2 } from "lucide-react";

export function Card({ title, icon: Icon, action, children, className = "" }) {
  return (
    <section className={`bg-white border border-slate-200 rounded-2xl shadow-soft p-4 sm:p-6 ${className}`}>
      {(title || action) && (
        <div className="flex items-center justify-between gap-3 mb-4">
          {title && (
            <h2 className="font-heading text-lg sm:text-xl font-bold text-ink-900 flex items-center gap-2">
              {Icon && <Icon className="w-5 h-5 text-brand-600" />}
              {title}
            </h2>
          )}
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function BigButton({ children, variant = "primary", className = "", loading, ...props }) {
  const styles = {
    primary: "bg-brand-600 text-white hover:bg-brand-700",
    outline: "bg-white border-2 border-slate-200 text-ink-800 hover:border-brand-600 hover:text-brand-700",
    success: "bg-emerald-600 text-white hover:bg-emerald-700",
    danger: "bg-red-600 text-white hover:bg-red-700",
    ghost: "text-ink-700 hover:bg-ink-50",
  };
  return (
    <button
      type="button"
      {...props}
      disabled={props.disabled || loading}
      className={`inline-flex items-center justify-center gap-2 px-5 py-3 rounded-xl text-base font-semibold transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed ${styles[variant]} ${className}`}
    >
      {loading && <Loader2 className="w-4 h-4 animate-spin" />}
      {children}
    </button>
  );
}

export const inputClass =
  "w-full px-4 py-3 rounded-xl border border-slate-300 text-base text-ink-900 bg-white focus:outline-none focus:border-brand-600 focus:ring-2 focus:ring-brand-100";

export function Field({ label, children, hint }) {
  return (
    <label className="block">
      <span className="block text-sm font-semibold text-ink-800 mb-1.5">{label}</span>
      {children}
      {hint && <span className="block text-xs text-slate-500 mt-1">{hint}</span>}
    </label>
  );
}

const STATUS = {
  normal: { cls: "bg-emerald-50 text-emerald-800 border-emerald-200", icon: CheckCircle2, label: "Normal" },
  low: { cls: "bg-amber-50 text-amber-800 border-amber-200", icon: CircleAlert, label: "Low" },
  high: { cls: "bg-amber-50 text-amber-800 border-amber-200", icon: CircleAlert, label: "High" },
  critical: { cls: "bg-red-50 text-red-800 border-red-200", icon: AlertTriangle, label: "Critical" },
};

/** Status always carries icon + label, never color alone. */
export function StatusBadge({ status }) {
  const s = STATUS[status] || STATUS.normal;
  const Icon = s.icon;
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-xs font-semibold ${s.cls}`}>
      <Icon className="w-3.5 h-3.5" />
      {s.label}
    </span>
  );
}

export function EmptyState({ icon: Icon, title, text }) {
  return (
    <div className="text-center py-8 px-4 text-slate-500">
      {Icon && <Icon className="w-10 h-10 mx-auto mb-2 text-brand-300" />}
      <p className="font-semibold text-ink-800">{title}</p>
      {text && <p className="text-sm mt-1">{text}</p>}
    </div>
  );
}

export function formatTime12(hhmm) {
  if (!hhmm) return "";
  const [h, m] = hhmm.split(":").map(Number);
  const suffix = h >= 12 ? "PM" : "AM";
  return `${((h + 11) % 12) + 1}:${String(m).padStart(2, "0")} ${suffix}`;
}

export function timeOfDayLabel(hhmm) {
  const h = Number(hhmm?.split(":")[0] || 0);
  if (h < 12) return "Subah · Morning";
  if (h < 17) return "Dopahar · Afternoon";
  if (h < 21) return "Shaam · Evening";
  return "Raat · Night";
}
