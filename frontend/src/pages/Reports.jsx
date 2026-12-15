import { FileSearch, ShieldCheck, Sparkles, Stethoscope } from "lucide-react";
import RecordsPanel from "../components/reports/RecordsPanel";

const STEPS = [
  { icon: FileSearch, title: "Upload", text: "A PDF or photo of a blood test, scan or discharge summary." },
  { icon: Sparkles, title: "AI explains", text: "Each value in plain language, with highs, lows and critical alerts." },
  { icon: Stethoscope, title: "Next step", text: "Which specialist to see, and how your values change over time." },
];

export default function Reports() {
  return (
    <div className="mesh-bg min-h-[70vh]">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12">
        <span className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full glass text-xs font-semibold text-brand-700">
          <FileSearch className="w-3.5 h-3.5" /> Report analysis
        </span>
        <h1 className="mt-4 font-heading text-3xl sm:text-4xl font-extrabold text-ink-900">
          Understand your <span className="text-gradient">medical reports</span>
        </h1>
        <p className="mt-3 text-ink-600 max-w-2xl">
          Upload your lab report and get a simple explanation of every value, what is out of range,
          and which doctor to consult.
        </p>

        <div className="mt-6 grid grid-cols-1 sm:grid-cols-3 gap-3">
          {STEPS.map(({ icon: Icon, title, text }) => (
            <div key={title} className="glass rounded-2xl p-4 flex gap-3">
              <span className="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 grid place-items-center shrink-0">
                <Icon className="w-5 h-5" />
              </span>
              <div>
                <p className="font-semibold text-ink-900 text-sm">{title}</p>
                <p className="text-xs text-ink-600 mt-0.5">{text}</p>
              </div>
            </div>
          ))}
        </div>

        <div className="mt-8">
          <RecordsPanel language="English" />
        </div>

        <p className="mt-6 text-xs text-ink-600 flex items-center gap-1.5">
          <ShieldCheck className="w-3.5 h-3.5 text-brand-500" />
          Your reports are private to your account. This is guidance, not a diagnosis: always confirm with a doctor.
        </p>
      </div>
    </div>
  );
}
