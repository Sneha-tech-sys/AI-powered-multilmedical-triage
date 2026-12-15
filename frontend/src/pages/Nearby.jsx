import { useState } from "react";
import { Link } from "react-router-dom";
import { Baby, Bone, Brain, Ear, Heart, MapPin, MessageSquareHeart, Smile, Sparkles, Stethoscope, Flower2, Pill } from "lucide-react";
import NearbyCare from "../components/NearbyCare";

const SPECIALTIES = [
  { name: "General Physician", icon: Stethoscope },
  { name: "Cardiologist", icon: Heart },
  { name: "Dermatologist", icon: Sparkles },
  { name: "Neurologist", icon: Brain },
  { name: "Orthopedic", icon: Bone },
  { name: "ENT", icon: Ear },
  { name: "Gastroenterologist", icon: Pill },
  { name: "Pediatrician", icon: Baby },
  { name: "Gynecologist", icon: Flower2 },
  { name: "Psychiatrist", icon: Smile },
];

export default function Nearby() {
  const [specialty, setSpecialty] = useState("General Physician");
  return (
    <div className="bg-gradient-to-b from-brand-50/70 via-white to-white min-h-[70vh]">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-white border border-slate-200 text-xs font-semibold text-brand-700 shadow-sm">
          <MapPin className="w-3.5 h-3.5" /> Doctors near me
        </span>
        <h1 className="mt-4 font-heading text-3xl sm:text-4xl font-extrabold text-ink-900">
          Find care <span className="text-brand-600">close to you</span>
        </h1>
        <p className="mt-3 text-ink-600 max-w-2xl">
          Pick a specialty. Book verified MediCare doctors online, or call and get directions to clinics around you.
        </p>
        <Link
          to="/chat"
          className="mt-3 inline-flex items-center gap-1.5 text-sm font-semibold text-brand-700 hover:underline"
        >
          <MessageSquareHeart className="w-4 h-4" /> Not sure which specialist? Ask the AI assistant
        </Link>

        <div className="mt-7 grid grid-cols-2 sm:grid-cols-5 gap-2" role="radiogroup" aria-label="Specialty">
          {SPECIALTIES.map(({ name, icon: Icon }) => {
            const active = name === specialty;
            return (
              <button
                key={name}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => setSpecialty(name)}
                className={`flex flex-col items-center gap-1.5 px-2 py-3 rounded-2xl border text-xs font-semibold transition-all ${
                  active
                    ? "bg-brand-600 border-brand-600 text-white shadow-lift -translate-y-0.5"
                    : "bg-white border-slate-200 text-ink-800 hover:border-brand-400 hover:-translate-y-0.5"
                }`}
              >
                <Icon className="w-5 h-5" />
                {name}
              </button>
            );
          })}
        </div>

        <div className="mt-8">
          {/* key resets results when the specialty changes */}
          <NearbyCare key={specialty} specialty={specialty} />
        </div>
      </div>
    </div>
  );
}
