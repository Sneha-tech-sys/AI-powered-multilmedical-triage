import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  Baby,
  Bone,
  Bot,
  Brain,
  CalendarCheck,
  Ear,
  Heart,
  HeartHandshake,
  MessageSquare,
  ShieldCheck,
  Sparkles,
  Stethoscope,
} from "lucide-react";
import api from "../services/api";
import BodyMap from "../components/BodyMap";
import DoctorCard from "../components/DoctorCard";
import SkeletonCard from "../components/SkeletonCard";

const TRUST_CARDS = [
  {
    icon: Bot,
    title: "24/7 Multilingual AI",
    description:
      "Chat in English, Hindi, Hinglish, or any language—our AI replies in your language and matches specialists.",
  },
  {
    icon: ShieldCheck,
    title: "Verified Specialists",
    description:
      "Board-certified doctors across 10 clinical departments with transparent consultation fees and patient reviews.",
  },
  {
    icon: CalendarCheck,
    title: "Instant Slot Booking",
    description:
      "Real-time 14-day slot availability, instant sandbox payment confirmation, and easy reschedule control.",
  },
];

const SPECIALITIES = [
  { name: "Cardiologist", label: "Cardiology & Heart", icon: Heart },
  { name: "Gynecologist", label: "Obstetrics & Gynaecology", icon: HeartHandshake },
  { name: "Pediatrician", label: "Pediatrics & Neonatology", icon: Baby },
  { name: "Orthopedic", label: "Orthopedics & Spine", icon: Bone },
  { name: "Neurologist", label: "Neurology & Brain", icon: Brain },
  { name: "Dermatologist", label: "Dermatology & Skin", icon: Sparkles },
  { name: "ENT", label: "ENT & Vision", icon: Ear },
  { name: "General Physician", label: "General Medicine", icon: Stethoscope },
];

export default function Home() {
  const [featuredDoctors, setFeaturedDoctors] = useState([]);
  const [loadingDoctors, setLoadingDoctors] = useState(true);

  useEffect(() => {
    let active = true;
    async function loadFeatured() {
      try {
        const res = await api.get("/api/doctors?featured=true");
        if (active) {
          setFeaturedDoctors(res.data.items || []);
        }
      } catch {
        if (active) setFeaturedDoctors([]);
      } finally {
        if (active) setLoadingDoctors(false);
      }
    }
    loadFeatured();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="bg-white">
      {/* Hero + Interactive Human Body Map */}
      <section className="bg-gradient-to-b from-[#FFF5F8] via-[#FFF9FB] to-white border-b border-rose-100">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12 lg:py-16">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
            <div className="lg:col-span-6 space-y-6">
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white border border-rose-200 text-[#E11D6C] text-xs font-semibold shadow-sm">
                <Stethoscope className="w-3.5 h-3.5" />
                <span>MediCare AI Multi-Super Speciality Hospital</span>
              </div>

              <h1 className="font-heading text-3xl sm:text-4xl lg:text-5xl font-light text-slate-900 leading-tight">
                Compassionate Care,{" "}
                <span className="font-semibold text-[#E11D6C]">AI-Guided</span> Precision
              </h1>

              <p className="text-base sm:text-lg text-slate-600 leading-relaxed max-w-xl">
                Describe your symptoms in any language or click directly on the interactive body map
                to receive instant triage guidance, verified specialist matching, and same-day
                appointment booking.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link
                  to="/chat"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-full bg-[#E11D6C] text-white font-medium text-sm shadow-sm hover:bg-[#BE185D] hover:scale-[1.02] transition-all duration-200"
                >
                  <MessageSquare className="w-4 h-4" />
                  Talk to AI Assistant
                </Link>
                <Link
                  to="/doctors"
                  className="inline-flex items-center gap-2 px-6 py-3 rounded-full border border-[#E11D6C]/40 bg-white text-slate-800 font-medium text-sm hover:border-[#E11D6C] hover:text-[#E11D6C] transition-all duration-200"
                >
                  Book An Appointment
                  <ArrowRight className="w-4 h-4" />
                </Link>
              </div>

              <div className="grid grid-cols-3 gap-4 pt-5 border-t border-rose-100 max-w-lg">
                <div>
                  <p className="font-heading font-semibold text-2xl text-[#E11D6C]">20+</p>
                  <p className="text-xs text-slate-500">Senior Specialists</p>
                </div>
                <div>
                  <p className="font-heading font-semibold text-2xl text-[#E11D6C]">10</p>
                  <p className="text-xs text-slate-500">Clinical Departments</p>
                </div>
                <div>
                  <p className="font-heading font-semibold text-2xl text-[#E11D6C]">Any</p>
                  <p className="text-xs text-slate-500">Chat Language</p>
                </div>
              </div>
            </div>

            <div className="lg:col-span-6" id="body-map">
              <BodyMap />
            </div>
          </div>
        </div>
      </section>

      {/* Specialities Band matching soft pink Motherland Hospital section */}
      <section className="bg-[#FFF5F8] border-b border-rose-100 py-14">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-10">
            <h2 className="font-heading text-2xl sm:text-3xl font-light text-slate-900">
              Our Clinical <span className="font-medium text-[#E11D6C]">Specialities</span>
            </h2>
            <p className="text-sm text-slate-600 mt-2">
              Comprehensive multi-speciality care delivered by experienced doctors and 24/7 AI
              triage support.
            </p>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 sm:gap-5">
            {SPECIALITIES.map((spec) => {
              const Icon = spec.icon;
              return (
                <Link
                  key={spec.name}
                  to={`/doctors?specialty=${encodeURIComponent(spec.name)}`}
                  className="group bg-white rounded-2xl border border-rose-100 p-5 text-center shadow-sm hover:shadow-md hover:border-rose-300 hover:-translate-y-1 transition-all duration-200"
                >
                  <div className="w-12 h-12 mx-auto rounded-2xl bg-[#FDF2F6] border border-rose-100 flex items-center justify-center text-[#E11D6C] mb-3 group-hover:bg-[#E11D6C] group-hover:text-white transition-colors duration-200">
                    <Icon className="w-5 h-5" />
                  </div>
                  <h3 className="font-heading font-medium text-sm text-slate-800 group-hover:text-[#E11D6C] transition-colors">
                    {spec.label}
                  </h3>
                </Link>
              );
            })}
          </div>

          <div className="text-center mt-8">
            <Link
              to="/doctors"
              className="inline-flex items-center gap-2 px-7 py-2.5 rounded-full bg-[#E11D6C] text-white text-sm font-medium hover:bg-[#BE185D] shadow-sm transition-colors duration-200"
            >
              View All
              <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
        </div>
      </section>

      {/* Find a Doctor (Crisp White Section matching screenshot) */}
      <section className="bg-white py-14">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-8">
            <div>
              <h2 className="font-heading font-light text-3xl text-slate-900">Find a Doctor</h2>
              <p className="text-sm text-slate-500 mt-1.5 max-w-xl">
                Our specialists at our multi-super speciality hospital deliver trusted,
                comprehensive care across every department.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2.5">
              <Link
                to="/doctors"
                className="inline-flex items-center gap-2 px-5 py-2 rounded-full border border-[#E11D6C]/40 bg-white text-xs font-medium text-slate-700 hover:border-[#E11D6C] hover:text-[#E11D6C] transition-colors"
              >
                All Doctors
              </Link>
              <Link
                to="/doctors"
                className="inline-flex items-center gap-1.5 px-5 py-2 rounded-full bg-[#E11D6C] text-white text-xs font-medium hover:bg-[#BE185D] shadow-sm transition-colors"
              >
                View All Specialities
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {loadingDoctors ? (
              <SkeletonCard count={4} />
            ) : featuredDoctors.length > 0 ? (
              featuredDoctors.map((doc) => <DoctorCard key={doc.id} doctor={doc} />)
            ) : (
              <div className="col-span-full bg-white border border-rose-100 rounded-2xl p-8 text-center text-sm text-slate-500">
                No doctors found yet. Run the backend seed script to populate specialists.
              </div>
            )}
          </div>
        </div>
      </section>

      {/* 3 Trust Cards */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pb-12">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {TRUST_CARDS.map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.title}
                className="bg-white border border-rose-100 rounded-2xl p-6 shadow-sm hover:shadow-md hover:border-rose-200 hover:-translate-y-1 transition-all duration-200"
              >
                <div className="w-11 h-11 rounded-2xl bg-[#FDF2F6] border border-rose-100 flex items-center justify-center text-[#E11D6C] mb-4">
                  <Icon className="w-5 h-5" />
                </div>
                <h2 className="font-heading font-semibold text-lg text-slate-900 mb-2">
                  {card.title}
                </h2>
                <p className="text-sm text-slate-600 leading-relaxed">{card.description}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Floating Quick Action Pill Bar (matching bottom magenta hospital shortcut bar) */}
      <div className="hidden md:flex justify-center pb-8 px-4">
        <div className="inline-flex items-center gap-2 px-4 py-2.5 rounded-full bg-gradient-to-r from-[#C8165D] via-[#E11D6C] to-[#BE185D] text-white shadow-lg">
          <Link
            to="/doctors"
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium hover:bg-white/15 transition-colors"
          >
            <CalendarCheck className="w-3.5 h-3.5" />
            Book an Appointment
          </Link>
          <span className="text-white/30">|</span>
          <Link
            to="/doctors"
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium hover:bg-white/15 transition-colors"
          >
            <Stethoscope className="w-3.5 h-3.5" />
            Find a Doctor
          </Link>
          <span className="text-white/30">|</span>
          <Link
            to="/chat"
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium hover:bg-white/15 transition-colors"
          >
            <MessageSquare className="w-3.5 h-3.5" />
            AI Symptom Triage
          </Link>
          <span className="text-white/30">|</span>
          <a
            href="#body-map"
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium hover:bg-white/15 transition-colors"
          >
            <Heart className="w-3.5 h-3.5" />
            Interactive Body Map
          </a>
        </div>
      </div>
    </div>
  );
}
