import { Link } from "react-router-dom";
import { BadgeCheck, Building2, Briefcase, Languages, Sparkles, Star } from "lucide-react";

export default function DoctorCard({ doctor, variant = "full" }) {
  const photoSrc = doctor.photo_url || doctor.photo;
  const experience = doctor.experience_years ?? doctor.experience;

  if (variant === "mini") {
    return (
      <div className="bg-white border border-slate-200 rounded-2xl p-3 hover:border-brand-600 hover:shadow-soft transition-all duration-200 flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <img
            src={photoSrc}
            alt={doctor.name}
            loading="lazy"
            decoding="async"
            className="w-12 h-12 rounded-xl object-cover object-top bg-brand-50 shrink-0"
          />
          <div className="min-w-0">
            <h4 className="font-bold text-sm text-ink-900 truncate">{doctor.name}</h4>
            <p className="text-xs text-brand-700 font-semibold truncate">{doctor.specialty}</p>
            <div className="flex items-center gap-1.5 text-xs text-ink-600 mt-0.5">
              <span className="inline-flex items-center gap-0.5 font-semibold text-ink-800">
                <Star className="w-3 h-3 fill-amber-400 text-amber-400" />
                {doctor.rating?.toFixed(1)}
              </span>
              <span aria-hidden="true">·</span>
              <span>{experience} yrs</span>
              <span aria-hidden="true">·</span>
              <span className="font-semibold text-ink-800">&#8377;{doctor.fee}</span>
            </div>
          </div>
        </div>
        <Link
          to={`/doctors/${doctor.id}`}
          className="shrink-0 px-3.5 py-2 rounded-lg bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700 transition-colors"
        >
          View
        </Link>
      </div>
    );
  }

  return (
    <article className="group bg-white border border-slate-200/80 rounded-3xl overflow-hidden shadow-soft hover:border-brand-300 hover:shadow-lift hover:-translate-y-1 transition-all duration-300 flex flex-col">
      <Link
        to={`/doctors/${doctor.id}`}
        className="relative block bg-gradient-to-b from-brand-50 to-brand-100/60 overflow-hidden"
        aria-label={`View profile of ${doctor.name}`}
      >
        <img
          src={photoSrc}
          alt={doctor.name}
          loading="lazy"
          decoding="async"
          className="w-full aspect-[4/3.4] object-cover object-top transition-transform duration-500 group-hover:scale-[1.04]"
        />
        <span className="absolute top-3 left-3 inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-white/95 backdrop-blur text-ink-900 text-xs font-bold shadow-sm">
          <Star className="w-3.5 h-3.5 fill-amber-400 text-amber-400" />
          {doctor.rating?.toFixed(1)}
        </span>
        <span className="absolute bottom-3 left-3 inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-ink-900/80 backdrop-blur text-white text-[11px] font-semibold">
          <Briefcase className="w-3 h-3" />
          {experience}+ yrs experience
        </span>
      </Link>

      <div className="p-5 flex-1 flex flex-col">
        <span className="self-start px-2.5 py-1 rounded-md bg-brand-50 text-brand-700 text-[11px] font-bold uppercase tracking-wider">
          {doctor.specialty}
        </span>
        <h3 className="mt-3 font-bold text-[17px] text-ink-900 leading-snug inline-flex items-center gap-1.5">
          {doctor.name}
          <BadgeCheck className="w-4 h-4 text-brand-600 shrink-0" aria-label="Verified" />
        </h3>
        <p className="mt-0.5 text-[13px] text-ink-600 line-clamp-1">{doctor.qualification}</p>

        <ul className="mt-4 space-y-2 text-[13px] text-ink-700">
          <li className="flex items-center gap-2">
            <Building2 className="w-4 h-4 text-ink-600/70 shrink-0" />
            <span className="truncate">{doctor.hospital}</span>
          </li>
          {doctor.languages && (
            <li className="flex items-center gap-2">
              <Languages className="w-4 h-4 text-ink-600/70 shrink-0" />
              <span className="truncate">{doctor.languages.join(", ")}</span>
            </li>
          )}
        </ul>

        {doctor.why_matched && (
          <div className="mt-4 rounded-xl bg-brand-50 px-3 py-2.5 text-xs text-ink-700 leading-snug">
            <span className="inline-flex items-center gap-1 font-bold text-brand-700">
              <Sparkles className="w-3.5 h-3.5" />
              Why matched:
            </span>{" "}
            <span className="line-clamp-2">{doctor.why_matched}</span>
          </div>
        )}

        <div className="mt-auto pt-5">
          <div className="pt-4 border-t border-slate-100 flex items-center justify-between gap-3">
            <div>
              <span className="block text-[11px] font-semibold uppercase tracking-wider text-ink-600/80">
                Consultation
              </span>
              <span className="text-lg font-extrabold text-ink-900">&#8377;{doctor.fee}</span>
            </div>
            <Link
              to={`/booking/${doctor.id}`}
              className="px-4 py-2.5 rounded-xl bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 transition-colors whitespace-nowrap"
            >
              Book visit
            </Link>
          </div>
        </div>
      </div>
    </article>
  );
}
