import { useState } from "react";
import { Link } from "react-router-dom";
import { BadgeCheck, Building2, Clock, Loader2, LocateFixed, MapPin, Navigation, Phone, Star, Video } from "lucide-react";
import api, { extractErrorMessage } from "../services/api";

const directionsUrl = (lat, lng) => `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
const mapSearchUrl = (specialty, coords) =>
  `https://www.google.com/maps/search/${encodeURIComponent(specialty || "doctor")}+near+me/` +
  (coords ? `@${coords.lat},${coords.lng},14z` : "");

const km = (d) => (d == null ? null : d < 1 ? `${Math.round(d * 1000)} m` : `${d.toFixed(1)} km`);

function getPosition() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Is browser me location support nahi hai."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => resolve({ lat: pos.coords.latitude, lng: pos.coords.longitude }),
      (err) =>
        reject(new Error(err.code === 1 ? "Location ki permission nahi mili. Browser settings me allow karein." : "Location nahi mil paayi, dobara try karein.")),
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 5 * 60 * 1000 }
    );
  });
}

function VerifiedDoctorRow({ doc }) {
  const far = doc.distance_km == null || doc.distance_km > 30;
  return (
    <li className="bg-white border border-slate-200 rounded-2xl p-3 flex items-center gap-3">
      <img src={doc.photo_url} alt="" loading="lazy" className="w-12 h-12 rounded-xl object-cover object-top bg-brand-50 shrink-0" />
      <div className="min-w-0 flex-1">
        <p className="font-bold text-sm text-ink-900 truncate flex items-center gap-1">
          {doc.name} <BadgeCheck className="w-4 h-4 text-brand-600 shrink-0" aria-label="Verified" />
        </p>
        <p className="text-xs text-brand-700 font-semibold truncate">{doc.specialty} · {doc.hospital}</p>
        <p className="text-xs text-ink-600 mt-0.5 flex flex-wrap items-center gap-x-2">
          <span className="inline-flex items-center gap-0.5"><Star className="w-3 h-3 fill-amber-400 text-amber-400" />{doc.rating?.toFixed(1)}</span>
          <span className="font-semibold text-ink-800">&#8377;{doc.fee}</span>
          {far ? (
            <span className="inline-flex items-center gap-0.5 text-emerald-700"><Video className="w-3 h-3" />Online consult</span>
          ) : (
            <span className="inline-flex items-center gap-0.5"><MapPin className="w-3 h-3" />{km(doc.distance_km)}</span>
          )}
        </p>
      </div>
      <Link to={`/doctors/${doc.id}`} className="shrink-0 px-3.5 py-2 rounded-lg bg-brand-600 text-white text-xs font-semibold hover:bg-brand-700">
        Book
      </Link>
    </li>
  );
}

function PlaceRow({ place }) {
  return (
    <li className="bg-white border border-slate-200 rounded-2xl p-3">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-bold text-sm text-ink-900 truncate flex items-center gap-1.5">
            <Building2 className="w-4 h-4 text-slate-500 shrink-0" /> {place.name}
          </p>
          <p className="text-xs text-ink-600 mt-0.5">
            {place.kind === "hospital" ? "Hospital" : place.kind === "doctor" ? "Doctor's clinic" : "Clinic"}
            {place.matches_specialty && <span className="ml-1.5 text-brand-700 font-semibold">· Specialty match</span>}
            {place.emergency && <span className="ml-1.5 text-red-700 font-semibold">· 24×7 Emergency</span>}
          </p>
          {place.address && <p className="text-xs text-slate-500 truncate">{place.address}</p>}
          {place.opening_hours && (
            <p className="text-xs text-slate-500 flex items-center gap-1"><Clock className="w-3 h-3" />{place.opening_hours}</p>
          )}
        </div>
        <span className="text-xs font-bold text-ink-800 whitespace-nowrap">{km(place.distance_km)}</span>
      </div>
      <div className="flex gap-2 mt-2">
        {place.phone && (
          <a href={`tel:${place.phone.split(";")[0].replace(/\s+/g, "")}`} className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-ink-800 hover:border-brand-600">
            <Phone className="w-3.5 h-3.5" /> Call
          </a>
        )}
        <a href={directionsUrl(place.latitude, place.longitude)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-200 text-xs font-semibold text-ink-800 hover:border-brand-600">
          <Navigation className="w-3.5 h-3.5" /> Directions
        </a>
      </div>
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
      setError(err instanceof Error && !err.response ? err.message : extractErrorMessage(err));
      setState("error");
    }
  };

  const verified = data ? data.verified_doctors : initialDoctors;

  return (
    <div className="space-y-4">
      {verified.length > 0 && (
        <div>
          <p className="text-xs font-semibold text-slate-600 mb-2">
            MediCare verified doctors — online booking &amp; payment
          </p>
          <ul className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
            {verified.slice(0, 4).map((doc) => <VerifiedDoctorRow key={doc.id} doc={doc} />)}
          </ul>
        </div>
      )}

      {state !== "done" && (
        <button
          type="button"
          onClick={locate}
          disabled={state === "loading"}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-white border-2 border-brand-600 text-brand-700 text-sm font-semibold hover:bg-brand-50 disabled:opacity-60"
        >
          {state === "loading" ? <Loader2 className="w-4 h-4 animate-spin" /> : <LocateFixed className="w-4 h-4" />}
          {state === "loading" ? "Paas ke clinics dhoondh rahe hain…" : `Mere paas ke ${specialty || "doctors"} dikhao`}
        </button>
      )}
      {state === "error" && <p className="text-sm text-red-700" role="alert">{error}</p>}

      {state === "done" && (
        <div>
          <p className="text-xs font-semibold text-slate-600 mb-2">
            Aapke {data.radius_km} km ke andar clinics &amp; hospitals (call karke appointment lein)
          </p>
          {data.nearby_places.length > 0 ? (
            <ul className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
              {data.nearby_places.slice(0, 8).map((p) => <PlaceRow key={p.id} place={p} />)}
            </ul>
          ) : (
            <p className="text-sm text-slate-600">Abhi aas-paas ka data nahi mila.</p>
          )}
          <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs">
            <a href={mapSearchUrl(specialty, coords)} target="_blank" rel="noopener noreferrer" className="font-semibold text-brand-700 hover:underline">
              Google Maps par aur dekhein →
            </a>
            <span className="text-slate-400">{data.attribution}</span>
          </div>
        </div>
      )}
    </div>
  );
}
