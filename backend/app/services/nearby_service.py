"""Nearby care: verified platform doctors sorted by distance, plus real clinics from OpenStreetMap.

Platform doctors are bookable (slots, payment, video consult). OpenStreetMap clinics are listed for
discovery only (call / directions), because we have no agreement to take bookings on their behalf.
Data from OpenStreetMap is © OpenStreetMap contributors, ODbL; the UI shows that attribution.
"""
from __future__ import annotations

import logging
import math
import time
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)

# Canonical specialty -> OSM `healthcare:speciality` values (https://wiki.openstreetmap.org/wiki/Key:healthcare:speciality)
OSM_SPECIALITY: dict[str, tuple[str, ...]] = {
    "Cardiologist": ("cardiology",),
    "Dermatologist": ("dermatology",),
    "Neurologist": ("neurology",),
    "General Physician": ("general", "internal", "family_medicine"),
    "Orthopedic": ("orthopaedics", "orthopedics", "trauma"),
    "ENT": ("otolaryngology", "ent"),
    "Gastroenterologist": ("gastroenterology",),
    "Pediatrician": ("paediatrics", "pediatrics"),
    "Gynecologist": ("gynaecology", "gynecology", "obstetrics"),
    "Psychiatrist": ("psychiatry",),
}

PHOTON_URL = "https://photon.komoot.io/api/"

FALLBACK_OVERPASS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)

_CACHE: dict[tuple, tuple[float, list[dict[str, Any]]]] = {}
_CACHE_TTL = 15 * 60
_CACHE_MAX = 256


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = math.radians(lat2 - lat1), math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


def _overpass_query(lat: float, lng: float, radius_m: int) -> str:
    # One selector keeps the query fast; clinics tagged healthcare=* almost always carry amenity=* too.
    return (
        f'[out:json][timeout:15];nwr["amenity"~"^(doctors|clinic|hospital)$"]'
        f"(around:{radius_m},{lat},{lng});out center 150;"
    )


def _address(tags: dict[str, str]) -> str:
    if tags.get("addr:full"):
        return tags["addr:full"]
    parts = [tags.get(k) for k in ("addr:housenumber", "addr:street", "addr:suburb", "addr:city", "addr:postcode")]
    return ", ".join(p for p in parts if p)


def _parse_elements(elements: list[dict[str, Any]], lat: float, lng: float) -> list[dict[str, Any]]:
    places: dict[str, dict[str, Any]] = {}
    for el in elements:
        tags = el.get("tags") or {}
        name = tags.get("name") or tags.get("name:en")
        if not name:
            continue
        plat = el.get("lat") or (el.get("center") or {}).get("lat")
        plng = el.get("lon") or (el.get("center") or {}).get("lon")
        if plat is None or plng is None:
            continue
        kind = tags.get("amenity") or tags.get("healthcare") or "clinic"
        kind = "hospital" if kind == "hospital" else "doctor" if kind in ("doctors", "doctor") else "clinic"
        key = f"{name.lower()}|{round(plat, 4)}|{round(plng, 4)}"
        places[key] = _place(el.get("type", "node"), el.get("id"), name, kind, tags, plat, plng, lat, lng)
    return sorted(places.values(), key=lambda p: p["distance_km"])


def _place(osm_type: str, osm_id: Any, name: str, kind: str, tags: dict[str, str], plat: float, plng: float,
           lat: float, lng: float, address: str = "") -> dict[str, Any]:
    specialities = [s.strip() for s in (tags.get("healthcare:speciality") or "").split(";") if s.strip()]
    return {
        "id": f"osm-{osm_type}-{osm_id}",
        "name": name,
        "kind": kind,
        "specialities": specialities,
        "address": address or _address(tags),
        "phone": tags.get("phone") or tags.get("contact:phone"),
        "website": tags.get("website") or tags.get("contact:website"),
        "opening_hours": tags.get("opening_hours"),
        "emergency": tags.get("emergency") == "yes",
        "latitude": plat,
        "longitude": plng,
        "distance_km": haversine_km(lat, lng, plat, plng),
        "osm_url": f"https://www.openstreetmap.org/{osm_type}/{osm_id}" if osm_id else None,
    }


def _from_geoapify(features: list[dict[str, Any]], lat: float, lng: float) -> list[dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for f in features:
        props = f.get("properties") or {}
        name = props.get("name")
        if not name or props.get("lat") is None or props.get("lon") is None:
            continue
        raw = (props.get("datasource") or {}).get("raw") or {}
        tags = {k: str(v) for k, v in raw.items()}
        cats = props.get("categories") or []
        kind = "hospital" if "healthcare.hospital" in cats else "clinic"
        osm_type = {"n": "node", "w": "way", "r": "relation"}.get(str(raw.get("osm_type", "")), "node")
        place = _place(osm_type, raw.get("osm_id"), name, kind, tags, props["lat"], props["lon"], lat, lng,
                       props.get("formatted", ""))
        out[f"{name.lower()}|{round(props['lat'], 4)}"] = place
    return sorted(out.values(), key=lambda p: p["distance_km"])


def _fetch_geoapify(lat: float, lng: float, radius_km: float, api_key: str) -> list[dict[str, Any]]:
    resp = httpx.get(
        "https://api.geoapify.com/v2/places",
        params={
            "categories": "healthcare.hospital,healthcare.clinic_or_praxis",
            "filter": f"circle:{lng},{lat},{int(radius_km * 1000)}",
            "bias": f"proximity:{lng},{lat}",
            "limit": 60,
            "apiKey": api_key,
        },
        timeout=10.0,
    )
    resp.raise_for_status()
    return _from_geoapify(resp.json().get("features", []), lat, lng)


def _from_photon(features: list[dict[str, Any]], lat: float, lng: float, radius_km: float) -> list[dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for f in features:
        props = f.get("properties") or {}
        coords = (f.get("geometry") or {}).get("coordinates") or []
        name = props.get("name")
        if not name or len(coords) != 2 or name.lower() in ("clinic", "hospital", "doctor", "doctors"):
            continue
        plng, plat = coords
        value = props.get("osm_value", "clinic")
        kind = "hospital" if value == "hospital" else "doctor" if value == "doctors" else "clinic"
        osm_type = {"N": "node", "W": "way", "R": "relation"}.get(str(props.get("osm_type", "")), "node")
        address = ", ".join(
            str(props[k]) for k in ("housenumber", "street", "district", "city", "postcode") if props.get(k)
        )
        place = _place(osm_type, props.get("osm_id"), name, kind, {}, plat, plng, lat, lng, address)
        if place["distance_km"] <= radius_km:
            out[f"{name.lower()}|{round(plat, 4)}"] = place
    return sorted(out.values(), key=lambda p: p["distance_km"])


def _fetch_photon(lat: float, lng: float, radius_km: float) -> list[dict[str, Any]]:
    """Photon (komoot) search over OpenStreetMap: keyless, so it is the default free source."""
    dlat = radius_km / 111.0
    dlng = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.01))
    features: list[dict[str, Any]] = []
    for term in ("hospital", "clinic"):
        resp = httpx.get(
            PHOTON_URL,
            params=[
                ("q", term),
                ("lat", lat),
                ("lon", lng),
                ("limit", 30),
                ("bbox", f"{lng - dlng},{lat - dlat},{lng + dlng},{lat + dlat}"),
                ("osm_tag", "amenity:hospital"),
                ("osm_tag", "amenity:clinic"),
                ("osm_tag", "amenity:doctors"),
            ],
            headers={"User-Agent": "MediCareAI/1.0 (doctor-finder demo)"},
            timeout=10.0,
        )
        resp.raise_for_status()
        features.extend(resp.json().get("features", []))
    places = _from_photon(features, lat, lng, radius_km)
    if not places:
        raise ValueError("no places from photon")
    return places


def _fetch_overpass(lat: float, lng: float, radius_km: float, url: str) -> list[dict[str, Any]]:
    resp = httpx.post(
        url,
        data={"data": _overpass_query(lat, lng, int(radius_km * 1000))},
        headers={"User-Agent": "MediCareAI/1.0 (doctor-finder demo)"},
        timeout=12.0,
    )
    resp.raise_for_status()
    payload = resp.json()  # mirrors answer errors as HTML or {"error": ...}: both count as failures
    if "elements" not in payload:
        raise ValueError(str(payload.get("error") or payload.get("remark") or "no elements")[:120])
    return _parse_elements(payload["elements"], lat, lng)


def fetch_osm_places(lat: float, lng: float, radius_km: float) -> list[dict[str, Any]]:
    """Nearby clinics/hospitals from OpenStreetMap data, cached ~15 min per ~1 km cell.

    Sources in order: Geoapify (when GEOAPIFY_API_KEY is set), Photon (keyless OSM search), then
    public Overpass mirrors. Returns [] when every source fails; the UI then offers a map search link.
    """
    cache_key = (round(lat, 2), round(lng, 2), int(radius_km))
    hit = _CACHE.get(cache_key)
    if hit and time.time() - hit[0] < _CACHE_TTL:
        return hit[1]

    settings = get_settings()
    sources: list[tuple[str, Any]] = []
    if settings.GEOAPIFY_API_KEY:
        sources.append(("geoapify", lambda: _fetch_geoapify(lat, lng, radius_km, settings.GEOAPIFY_API_KEY)))
    sources.append(("photon", lambda: _fetch_photon(lat, lng, radius_km)))
    for url in [settings.OVERPASS_URL, *(u for u in FALLBACK_OVERPASS if u != settings.OVERPASS_URL)]:
        sources.append((url, lambda url=url: _fetch_overpass(lat, lng, radius_km, url)))

    places: list[dict[str, Any]] | None = None
    for name, fetch in sources:
        try:
            places = fetch()
            break
        except Exception as exc:  # network, rate limit, ban, bad JSON: try the next source
            logger.warning("Nearby places lookup failed at %s: %s", name, exc)
    if places is None:
        return []

    if len(_CACHE) >= _CACHE_MAX:
        _CACHE.pop(next(iter(_CACHE)))
    _CACHE[cache_key] = (time.time(), places)
    return places


def rank_places_for_specialty(places: list[dict[str, Any]], specialty: str | None) -> list[dict[str, Any]]:
    """Put places tagged with the wanted specialty first, then hospitals (which cover most), then the rest."""
    wanted = set(OSM_SPECIALITY.get(specialty or "", ()))

    def score(p: dict[str, Any]) -> tuple[int, float]:
        if wanted and wanted & set(p["specialities"]):
            tier = 0
        elif p["kind"] == "hospital":
            tier = 1
        else:
            tier = 2
        return tier, p["distance_km"]

    ranked = sorted(places, key=score)
    for p in ranked:
        p["matches_specialty"] = bool(wanted and wanted & set(p["specialities"]))
    return ranked
