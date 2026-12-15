import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { useToast } from "../context/ToastContext";

const STYLES = {
  success: "bg-white border-brand-600 text-slate-800",
  error: "bg-white border-red-600 text-slate-800",
  info: "bg-white border-brand-300 text-slate-800",
};

const ICONS = {
  success: <CheckCircle2 className="w-5 h-5 text-brand-600 shrink-0" />,
  error: <AlertCircle className="w-5 h-5 text-[#DC2626] shrink-0" />,
  info: <Info className="w-5 h-5 text-brand-600 shrink-0" />,
};

export default function ToastContainer() {
  const { toasts, removeToast } = useToast();

  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="fixed top-24 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none"
    >
      {toasts.map((toast) => (
        <div
          key={toast.id}
          role="status"
          className={`pointer-events-auto flex items-start gap-3 p-3.5 rounded-2xl border-l-4 border border-slate-200 shadow-md transition-all duration-200 ${
            STYLES[toast.type] || STYLES.info
          }`}
        >
          {ICONS[toast.type] || ICONS.info}
          <p className="text-sm font-medium flex-1 leading-snug">{toast.message}</p>
          <button
            type="button"
            onClick={() => removeToast(toast.id)}
            aria-label="Close notification"
            className="text-slate-400 hover:text-slate-700 transition-colors"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
      ))}
    </div>
  );
}
