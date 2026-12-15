import { useState } from "react";
import { Link } from "react-router-dom";
import {
  BadgeCheck,
  Building2,
  Clock,
  ExternalLink,
  Hospital,
  Loader2,
  LocateFixed,
  MapPin,
  Navigation,
  Phone,
  Star,
  Stethoscope,
  Video,
} from "lucide-react";
import api, { extractErrorMessage } from "../services/api";

const directionsUrl = (lat, lng) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
const mapSearchUrl = (specialty, coords) =>
  `https://www.google.com/maps/search/${encodeURIComponent(specialty || "doctor")}+near+me/` +
  (coords ? `@${coords.lat},${coords.lng},14z` : "");

const km = (d) => (d == null ? null : d < 1 ? `${Math.round(d * 1000)} m` : `${d.toFixed(1)} km`);

function getPosition() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Your browser doesn't support location access."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
      (err) =>
        reject(
          new Error(
            err.code === 1
              ? "Location permission was denied. Allow location for this site in your browser settings and try again."
              : "We couldn't get your location. Please try again."
          )
        ),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 5 * 60 * 1000 }
    );
  });
}

function SectionLabel({ icon: Icon, children, hint }) {
  return (
    <div className="flex items-end justify-between gap-2 mb-2.5">
      <p className="text-xs font-bold uppercase tracking-wider text-ink-700 flex items-center gap-1.5">
        <Icon className="w-4 h-4 text-brand-600" /> {children}
      </p>
      {hint && <span className="text-[11px] text-slate-500">{hint}</span>}
    </div>
  );
}

function VerifiedDoctorCard({ doc }) {
  const far = doc.distance_km == null || doc.distance_km > 30;
  return (
    <li className="group relative bg-white border border-slate-200 rounded-2xl p-3.5 flex items-center gap-3 shadow-sm hover:shadow-lift hover:border-brand-300 transition-all">
      <img
        src={doc.photo_url || doc.photo}
        alt=""
        loading="lazy"
        className="w-14 h-14 rounded-xl object-cover object-top bg-brand-50 shrink-0 ring-2 ring-white shadow"
      />
      <div className="min-w-0 flex-1">
        <p className="font-bold text-[15px] text-ink-900 truncate flex items-center gap-1">
          {doc.name}
          <BadgeCheck className="w-4 h-4 text-brand-600 shrink-0" aria-label="Verified doctor" />
        </p>
        <p className="text-xs text-brand-700 font-semibold truncate">{doc.specialty}</p>
        <p className="text-xs text-slate-500 truncate">{doc.hospital}</p>
        <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] font-semibold">
          <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md bg-amber-50 text-amber-800">
            <Star className="w-3 h-3 fill-amber-400 text-amber-400" />
            {doc.rating?.toFixed(1)}
          </span>
          <span className="px-1.5 py-0.5 rounded-md bg-slate-100 text-ink-800">&#8377;{doc.fee}</span>
          {far ? (
            <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md bg-emerald-50 text-emerald-700">
              <Video className="w-3 h-3" /> Video consult
            </span>
          ) : (
            <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md bg-brand-50 text-brand-700">
              <MapPin className="w-3 h-3" /> {km(doc.distance_km)}
            </span>
          )}
        </div>
      </div>
      <Link
        to={`/doctors/${doc.id}`}
        className="shrink-0 self-center px-4 py-2 rounded-xl bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 shadow-sm transition-colors"
      >
        Book
      </Link>
    </li>
  );
}

function PlaceCard({ place }) {
  const Icon = place.kind === "hospital" ? Hospital : place.kind === "doctor" ? Stethoscope : Building2;
  const label = place.kind === "hospital" ? "Hospital" : place.kind === "doctor" ? "Doctor's clinic" : "Clinic";
  return (
    <li className="bg-white border border-slate-200 rounded-2xl p-3.5 shadow-sm hover:shadow-lift hover:border-brand-300 transition-all flex flex-col">
      <div className="flex items-start gap-3">
        <span className="w-10 h-10 rounded-xl bg-brand-50 text-brand-600 grid place-items-center shrink-0">
          <Icon className="w-5 h-5" />
        </span>
        <div className="min-w-0 flex-1">
          <p className="font-bold text-[15px] text-ink-900 truncate">{place.name}</p>
          <p className="text-xs text-slate-600 flex flex-wrap gap-x-1.5">
            <span>{label}</span>
            {place.matches_specialty && <span className="text-brand-700 font-semibold">· Specialty match</span>}
            {place.emergency && <span className="text-red-700 font-semibold">· 24×7 emergency</span>}
          </p>
          {place.address && <p className="text-xs text-slate-500 truncate mt-0.5">{place.address}</p>}
          {place.opening_hours && (
            <p className="text-xs text-slate-500 flex items-center gap-1 mt-0.5 truncate">
              <Clock className="w-3 h-3 shrink-0" /> {place.opening_hours}
            </p>
          )}
        </div>
        <span className="text-xs font-bold text-brand-700 bg-brand-50 px-2 py-1 rounded-lg whitespace-nowrap">
          {km(place.distance_km)}
        </span>
      </div>
      <div className="flex gap-2 mt-3 pt-3 border-t border-slate-100">
        {place.phone && (
          <a
            href={`tel:${place.phone.split(";")[0].replace(/\s+/g, "")}`}
            className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl border border-slate-200 text-xs font-semibold text-ink-800 hover:border-brand-600 hover:text-brand-700"
          >
            <Phone className="w-3.5 h-3.5" /> Call
          </a>
        )}
        <a
          href={directionsUrl(place.latitude, place.longitude)}
          target="_blank"
          rel="noopener noreferrer"
          className="flex-1 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-ink-900 text-white text-xs font-semibold hover:bg-ink-800"
        >
          <Navigation className="w-3.5 h-3.5" /> Directions
        </a>
      </div>
    </li>
  );
}

function PlaceSkeleton() {
  return (
    <li className="bg-white border border-slate-200 rounded-2xl p-3.5 animate-pulse">
      <div className="flex gap-3">
        <span className="w-10 h-10 rounded-xl bg-slate-100" />
        <div className="flex-1 space-y-2">
          <span className="block h-3.5 w-2/3 rounded bg-slate-100" />
          <span className="block h-3 w-1/3 rounded bg-slate-100" />
        </div>
      </div>
      <span className="block mt-4 h-8 rounded-xl bg-slate-100" />
    </li>
  );
}

/**
 * Nearby care for a specialty: bookable verified doctors (nearest first) and real clinics around the user.
 * `initialDoctors` (e.g. from the AI reply) are shown before the user shares location.
 */
export default function NearbyCare({ specialty, initialDoctors = [] }) {
  const [state, setState] = useState("idle"); // idle | loading | done | error
  const [error, setError] = useState("");
  const [coords, setCoords] = useState(null);
  const [data, setData] = useState(null);

  const locate = async () => {
    setState("loading");
    setError("");
    try {
      const pos = coords || (await getPosition());
      setCoords(pos);
      const res = await api.get("/api/doctors/nearby", {
        params: { lat: pos.lat, lng: pos.lng, specialty: specialty || undefined, radius_km: 5 },
        timeout: 30000,
      });
      setData(res.data);
      setState("done");
    } catch (err) {
      setError(err?.isAxiosError ? extractErrorMessage(err) : err.message);
      setState("error");
    }
  };

  const verified = data ? data.verified_doctors : initialDoctors;

  return (
    <div className="space-y-5">
      {verified.length > 0 && (
        <section>
          <SectionLabel icon={BadgeCheck} hint="Online booking · secure payment">
            Verified MediCare doctors
          </SectionLabel>
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {verified.slice(0, 4).map((doc) => (
              <VerifiedDoctorCard key={doc.id} doc={doc} />
            ))}
          </ul>
        </section>
      )}

      {state !== "done" && (
        <div className="rounded-2xl border border-brand-200 bg-gradient-to-r from-brand-50 to-white p-4 flex flex-col sm:flex-row sm:items-center gap-3">
          <span className="w-11 h-11 rounded-xl bg-brand-600 text-white grid place-items-center shrink-0 shadow">
            <MapPin className="w-5 h-5" />
          </span>
          <div className="flex-1">
            <p className="font-bold text-ink-900">Find {specialty ? `${specialty}s` : "doctors"} near you</p>
            <p className="text-sm text-slate-600">We use your location only for this search and never store it.</p>
          </div>
          <button
            type="button"
            onClick={locate}
            disabled={state === "loading"}
            className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-brand-600 text-white text-sm font-semibold hover:bg-brand-700 disabled:opacity-70 shadow-sm"
          >
            {state === "loading" ? <Loader2 className="w-4 h-4 animate-spin" /> : <LocateFixed className="w-4 h-4" />}
            {state === "loading" ? "Searching nearby…" : "Use my location"}
          </button>
        </div>
      )}
      {state === "error" && (
        <p className="text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl px-3 py-2" role="alert">
          {error}
        </p>
      )}

      {state === "loading" && (
        <ul className="grid grid-cols-1 md:grid-cols-2 gap-3" aria-hidden="true">
          {[0, 1, 2, 3].map((i) => <PlaceSkeleton key={i} />)}
        </ul>
      )}

      {state === "done" && (
        <section>
          <SectionLabel icon={Hospital} hint={`Within ${data.radius_km} km · call to book`}>
            Clinics &amp; hospitals near you
          </SectionLabel>
          {data.nearby_places.length > 0 ? (
            <ul className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {data.nearby_places.slice(0, 8).map((p) => (
                <PlaceCard key={p.id} place={p} />
              ))}
            </ul>
          ) : (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-5 text-center">
              <p className="font-semibold text-ink-900">We couldn't load nearby clinics right now.</p>
              <p className="text-sm text-slate-600 mt-1">Open the same search in Google Maps instead.</p>
            </div>
          )}
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs">
            <a
              href={mapSearchUrl(specialty, coords)}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 font-semibold text-brand-700 hover:underline"
            >
              See more on Google Maps <ExternalLink className="w-3.5 h-3.5" />
            </a>
            <span className="text-slate-400">{data.attribution}</span>
          </div>
        </section>
      )}
    </div>
  );
}
