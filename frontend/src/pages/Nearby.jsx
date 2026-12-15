import { useState } from "react";
import { MapPin } from "lucide-react";
import NearbyCare from "../components/NearbyCare";

const SPECIALTIES = [
  "General Physician",
  "Cardiologist",
  "Dermatologist",
  "Neurologist",
  "Orthopedic",
  "ENT",
  "Gastroenterologist",
  "Pediatrician",
  "Gynecologist",
  "Psychiatrist",
];

export default function Nearby() {
  const [specialty, setSpecialty] = useState("General Physician");
  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-10">
      <h1 className="font-heading text-3xl font-extrabold text-ink-900 flex items-center gap-2">
        <MapPin className="w-7 h-7 text-brand-600" /> Doctors near me
      </h1>
      <p className="mt-2 text-ink-600">
        Specialist chuniye. Verified doctors ke saath online booking hoti hai, aur aas-paas ke clinics ke liye call ya
        directions milte hain. Pata nahi kaunsa specialist? <a href="/chat" className="text-brand-700 font-semibold hover:underline">AI se poochiye</a>.
      </p>
      <div className="mt-6 flex flex-wrap gap-2" role="radiogroup" aria-label="Specialty">
        {SPECIALTIES.map((s) => (
          <button
            key={s}
            type="button"
            role="radio"
            aria-checked={s === specialty}
            onClick={() => setSpecialty(s)}
            className={`px-3.5 py-1.5 rounded-full border text-sm font-semibold ${
              s === specialty ? "bg-brand-600 border-brand-600 text-white" : "bg-white border-slate-200 text-ink-800 hover:border-brand-600"
            }`}
          >
            {s}
          </button>
        ))}
      </div>
      <div className="mt-6">
        {/* key resets results when the specialty changes */}
        <NearbyCare key={specialty} specialty={specialty} />
      </div>
    </div>
  );
}
