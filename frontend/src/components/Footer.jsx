import { Link } from "react-router-dom";
import { Clock, MapPin, PhoneCall, ShieldCheck, Siren } from "lucide-react";
import BrandMark from "./BrandMark";

const DEPARTMENTS = [
  ["Cardiology", "Cardiologist"],
  ["Neurology", "Neurologist"],
  ["Orthopaedics", "Orthopedic"],
  ["Gynaecology", "Gynecologist"],
  ["Paediatrics", "Pediatrician"],
  ["Dermatology", "Dermatologist"],
];

export default function Footer() {
  return (
    <footer className="bg-ink-950 text-ink-100 mt-20">
      {/* Emergency strip */}
      <div className="bg-red-600">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4 flex flex-col sm:flex-row items-center justify-between gap-3 text-white">
          <p className="inline-flex items-center gap-2.5 text-sm sm:text-base font-semibold">
            <Siren className="w-5 h-5 shrink-0" />
            Medical emergency? Chest pain, breathing difficulty or severe injury: don’t wait.
          </p>
          <a
            href="tel:108"
            className="inline-flex items-center gap-2 px-5 py-2 rounded-xl bg-white text-red-700 text-sm font-bold hover:bg-red-50 transition-colors"
          >
            <PhoneCall className="w-4 h-4" />
            Call 108 / 112
          </a>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-14 pb-8">
        <div className="grid grid-cols-2 md:grid-cols-12 gap-10">
          <div className="col-span-2 md:col-span-4">
            <div className="flex items-center gap-3 mb-4">
              <BrandMark className="w-10 h-10" />
              <span className="font-heading font-extrabold text-xl text-white tracking-tight">
                MediCare<span className="text-brand-300">AI</span>
              </span>
            </div>
            <p className="text-sm leading-relaxed text-ink-100/75 max-w-sm">
              A multi-super speciality hospital pairing experienced specialists with a multilingual
              AI assistant, so every patient reaches the right doctor, faster.
            </p>
            <p className="mt-5 inline-flex items-start gap-2 text-xs text-ink-100/70 max-w-sm">
              <ShieldCheck className="w-4 h-4 text-brand-300 shrink-0 mt-px" />
              AI triage offers guidance only and does not replace a clinical diagnosis.
            </p>
          </div>

          <div className="md:col-span-2">
            <h3 className="text-sm font-bold text-white mb-4">Patients</h3>
            <ul className="space-y-2.5 text-sm text-ink-100/75">
              <li><Link to="/doctors" className="hover:text-white transition-colors">Find a Doctor</Link></li>
              <li><Link to="/doctors" className="hover:text-white transition-colors">Book Appointment</Link></li>
              <li><Link to="/chat" className="hover:text-white transition-colors">AI Symptom Check</Link></li>
              <li><Link to="/dashboard" className="hover:text-white transition-colors">My Dashboard</Link></li>
            </ul>
          </div>

          <div className="md:col-span-2">
            <h3 className="text-sm font-bold text-white mb-4">Departments</h3>
            <ul className="space-y-2.5 text-sm text-ink-100/75">
              {DEPARTMENTS.map(([label, key]) => (
                <li key={key}>
                  <Link to={`/doctors?specialty=${encodeURIComponent(key)}`} className="hover:text-white transition-colors">
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div className="col-span-2 md:col-span-4">
            <h3 className="text-sm font-bold text-white mb-4">Contact &amp; Timings</h3>
            <ul className="space-y-3.5 text-sm text-ink-100/75">
              <li className="flex gap-3">
                <PhoneCall className="w-4 h-4 text-brand-300 shrink-0 mt-0.5" />
                <span>
                  Appointments: <a href="tel:+919876543210" className="text-white font-semibold hover:underline">+91 98765 43210</a>
                  <br />
                  Helpdesk: <a href="tel:+919876500112" className="text-white font-semibold hover:underline">+91 98765 00112</a>
                </span>
              </li>
              <li className="flex gap-3">
                <Clock className="w-4 h-4 text-brand-300 shrink-0 mt-0.5" />
                <span>
                  OPD: Mon–Sat, 8:00 AM – 8:00 PM
                  <br />
                  Emergency &amp; AI assistant: 24×7
                </span>
              </li>
              <li className="flex gap-3">
                <MapPin className="w-4 h-4 text-brand-300 shrink-0 mt-0.5" />
                <span>10 clinical departments · 20+ senior specialists</span>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-12 pt-6 border-t border-white/10 flex flex-col sm:flex-row justify-between gap-2 text-xs text-ink-100/60 lg:pr-72">
          <p>&copy; {new Date().getFullYear()} MediCare AI Hospital Systems. All rights reserved.</p>
          <p>Sandbox payments · Clinical demo environment</p>
        </div>
      </div>
    </footer>
  );
}
