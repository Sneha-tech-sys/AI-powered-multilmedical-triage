import { Link } from "react-router-dom";
import { Building2, Clock, Languages, Star } from "lucide-react";

export default function DoctorCard({ doctor, variant = "full" }) {
  const photoSrc = doctor.photo_url || doctor.photo;
  const experience = doctor.experience_years ?? doctor.experience;

  if (variant === "mini") {
    return (
      <div className="bg-white border border-rose-100 rounded-2xl p-3 shadow-sm hover:shadow-md hover:border-rose-200 transition-all duration-200 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <img
            src={photoSrc}
            alt={doctor.name}
            className="w-12 h-12 rounded-xl object-cover object-top bg-white border border-rose-100 shrink-0"
          />
          <div className="min-w-0">
            <h4 className="font-heading font-semibold text-sm text-slate-900 truncate">
              {doctor.name}
            </h4>
            <p className="text-xs text-[#E11D6C] font-medium truncate">{doctor.specialty}</p>
            <div className="flex items-center gap-2 text-xs text-slate-500 mt-0.5">
              <span className="inline-flex items-center gap-0.5 text-amber-600 font-medium">
                <Star className="w-3 h-3 fill-amber-500 text-amber-500" />
                {doctor.rating?.toFixed(1)}
              </span>
              <span>&bull;</span>
              <span>{experience} yrs</span>
              <span>&bull;</span>
              <span className="font-semibold text-slate-700">&#8377;{doctor.fee}</span>
            </div>
          </div>
        </div>
        <Link
          to={`/doctors/${doctor.id}`}
          className="shrink-0 px-3.5 py-1.5 rounded-full bg-[#E11D6C] text-white text-xs font-medium hover:bg-[#BE185D] transition-colors duration-200"
        >
          View Profile
        </Link>
      </div>
    );
  }

  return (
    <article className="bg-white border border-rose-100 rounded-2xl overflow-hidden shadow-sm hover:shadow-lg hover:border-rose-200 hover:-translate-y-1 transition-all duration-200 flex flex-col justify-between group">
      <div>
        {/* Studio Portrait Header matching Motherland Hospital doctor cards */}
        <div className="relative bg-gradient-to-b from-white via-white to-[#FFF5F8] pt-4 px-4 border-b border-rose-50 flex justify-center">
          <img
            src={photoSrc}
            alt={doctor.name}
            className="w-full h-52 object-cover object-top rounded-t-xl transition-transform duration-300 group-hover:scale-[1.03]"
          />
          <span className="absolute top-3 right-3 inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white/95 border border-rose-100 text-[#E11D6C] text-xs font-semibold shadow-sm">
            <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" />
            {doctor.rating?.toFixed(1)}
          </span>
        </div>

        <div className="p-5 pb-3">
          <div className="text-center mb-3">
            <h3 className="font-heading font-semibold text-base text-slate-900 leading-snug">
              {doctor.name}
            </h3>
            <p className="text-sm font-medium text-[#E11D6C] mt-0.5">{doctor.specialty}</p>
            <p className="text-xs text-slate-500 mt-0.5 truncate">{doctor.qualification}</p>
          </div>

          <div className="space-y-1.5 text-xs text-slate-600 pt-2 border-t border-rose-50">
            <div className="flex items-center gap-2">
              <Clock className="w-3.5 h-3.5 text-[#E11D6C] shrink-0" />
              <span>{experience} years clinical experience</span>
            </div>
            <div className="flex items-center gap-2">
              <Building2 className="w-3.5 h-3.5 text-[#E11D6C] shrink-0" />
              <span className="truncate">{doctor.hospital}</span>
            </div>
            {doctor.languages && (
              <div className="flex items-center gap-2">
                <Languages className="w-3.5 h-3.5 text-[#E11D6C] shrink-0" />
                <span className="truncate">{doctor.languages.join(", ")}</span>
              </div>
            )}
          </div>

          {doctor.why_matched && (
            <div className="mt-3 rounded-xl bg-[#FFF5F8] border border-rose-100 px-3 py-2 text-[11px] text-slate-700 leading-snug">
              <span className="font-semibold text-[#E11D6C]">Why matched: </span>
              <span>{doctor.why_matched}</span>
            </div>
          )}
        </div>
      </div>

      <div className="px-5 pb-5 pt-3 border-t border-rose-50 flex items-center justify-between gap-2">
        <div>
          <span className="text-[10px] uppercase tracking-wider text-slate-400 block">
            Consultation
          </span>
          <span className="text-base font-bold text-slate-900">&#8377;{doctor.fee}</span>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to={`/doctors/${doctor.id}`}
            className="px-3.5 py-2 rounded-full border border-rose-200 text-xs font-medium text-slate-700 hover:border-[#E11D6C] hover:text-[#E11D6C] transition-colors duration-200"
          >
            Profile
          </Link>
          <Link
            to={`/booking/${doctor.id}`}
            className="px-4 py-2 rounded-full bg-[#E11D6C] text-white text-xs font-medium hover:bg-[#BE185D] shadow-sm transition-colors duration-200"
          >
            Book Slot
          </Link>
        </div>
      </div>
    </article>
  );
}
