import { CalendarCheck, Languages, ShieldCheck } from "lucide-react";
import BrandMark from "./BrandMark";

const POINTS = [
  [CalendarCheck, "Book and reschedule appointments in seconds"],
  [Languages, "AI symptom guidance in English, हिंदी & Hinglish"],
  [ShieldCheck, "Your records and payments, kept private and secure"],
];

/** Split-screen shell for Login / Register: brand story on the left, form on the right. */
export default function AuthLayout({ children }) {
  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-10 lg:py-16">
      <div className="grid lg:grid-cols-2 bg-white rounded-3xl border border-slate-200 shadow-lift overflow-hidden">
        <aside className="hidden lg:flex relative flex-col justify-between p-12 bg-gradient-to-br from-brand-600 via-brand-700 to-ink-900 text-white overflow-hidden">
          <div aria-hidden="true" className="absolute -right-24 -bottom-24 w-96 h-96 rounded-full border-[48px] border-white/5" />
          <div className="relative flex items-center gap-3">
            <BrandMark className="w-11 h-11" />
            <span className="font-heading font-extrabold text-xl tracking-tight">
              MediCare<span className="text-brand-200">AI</span>
            </span>
          </div>
          <div className="relative">
            <h2 className="font-heading text-3xl font-extrabold leading-tight text-white">
              Your health, in expert hands.
            </h2>
            <p className="mt-3 text-brand-100 leading-relaxed">
              One account for appointments, payments, prescriptions and your AI health assistant.
            </p>
            <ul className="mt-8 space-y-4">
              {POINTS.map(([Icon, text]) => (
                <li key={text} className="flex items-center gap-3 text-[15px]">
                  <span className="w-9 h-9 rounded-xl bg-white/10 grid place-items-center shrink-0">
                    <Icon className="w-5 h-5" />
                  </span>
                  {text}
                </li>
              ))}
            </ul>
          </div>
          <p className="relative text-xs text-brand-100/80">
            Emergency? Call 108 / 112 immediately.
          </p>
        </aside>
        <div className="p-6 sm:p-10 lg:p-12 flex flex-col justify-center">{children}</div>
      </div>
    </div>
  );
}
