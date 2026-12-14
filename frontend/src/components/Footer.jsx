import { Link } from "react-router-dom";
import { HeartPulse, PhoneCall, ShieldCheck } from "lucide-react";

export default function Footer() {
  return (
    <footer className="bg-[#FFF5F8] border-t border-rose-100 mt-16">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div className="md:col-span-2">
            <div className="flex items-center gap-2.5 mb-3">
              <div className="w-9 h-9 rounded-full bg-[#E11D6C] flex items-center justify-center text-white shadow-sm">
                <HeartPulse className="w-4 h-4" />
              </div>
              <span className="font-heading font-semibold text-lg text-slate-900">
                MediCare <span className="text-[#E11D6C]">AI</span>
              </span>
            </div>
            <p className="text-sm text-slate-600 max-w-md leading-relaxed">
              Multi-super speciality hospital management and multilingual AI symptom triage platform
              connecting patients with verified specialists across 10 core medical departments.
            </p>
            <div className="mt-4 inline-flex items-center gap-2 text-xs text-slate-600 bg-white border border-rose-100 rounded-full px-4 py-2 shadow-sm">
              <ShieldCheck className="w-4 h-4 text-[#E11D6C]" />
              <span>AI triage provides guidance only and does not replace a clinical diagnosis.</span>
            </div>
          </div>

          <div>
            <h3 className="font-heading font-semibold text-sm text-slate-900 mb-3">Quick Links</h3>
            <ul className="space-y-2 text-sm text-slate-600">
              <li>
                <Link to="/" className="hover:text-[#E11D6C] transition-colors">
                  Home &amp; Body Map
                </Link>
              </li>
              <li>
                <Link to="/doctors" className="hover:text-[#E11D6C] transition-colors">
                  Find a Doctor
                </Link>
              </li>
              <li>
                <Link to="/chat" className="hover:text-[#E11D6C] transition-colors">
                  AI Triage Assistant
                </Link>
              </li>
              <li>
                <Link to="/dashboard" className="hover:text-[#E11D6C] transition-colors">
                  Patient Dashboard
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="font-heading font-semibold text-sm text-slate-900 mb-3">Emergency Desk</h3>
            <div className="p-4 rounded-2xl border border-rose-200 bg-white shadow-sm">
              <div className="flex items-center gap-2 text-[#E11D6C] font-semibold text-sm mb-1">
                <PhoneCall className="w-4 h-4" />
                <span>24/7 Emergency Care</span>
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">
                For severe chest pain, breathing difficulty, or acute trauma, call emergency services
                (108 / 112 / 911) immediately.
              </p>
            </div>
          </div>
        </div>

        <div className="mt-8 pt-6 border-t border-rose-200/60 flex flex-col sm:flex-row justify-between items-center gap-3 text-xs text-slate-500">
          <p>&copy; {new Date().getFullYear()} MediCare AI Hospital Systems. All rights reserved.</p>
          <p>Sandbox Payment &amp; Clinical Demo Environment</p>
        </div>
      </div>
    </footer>
  );
}
