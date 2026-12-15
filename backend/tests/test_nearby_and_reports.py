import pytest

import app.routers.doctors as doctors_router
from app.services.nearby_service import _parse_elements, rank_places_for_specialty


def test_osm_parsing_and_specialty_ranking():
    elements = [
        {"type": "node", "id": 1, "lat": 28.63, "lon": 77.22,
         "tags": {"amenity": "clinic", "name": "Heart Clinic", "healthcare:speciality": "cardiology"}},
        {"type": "way", "id": 2, "center": {"lat": 28.632, "lon": 77.217}, "tags": {"amenity": "hospital", "name": "City Hospital"}},
        {"type": "node", "id": 3, "lat": 28.631, "lon": 77.217, "tags": {"amenity": "doctors"}},  # no name: skipped
    ]
    ranked = rank_places_for_specialty(_parse_elements(elements, 28.6315, 77.2167), "Cardiologist")
    assert [p["name"] for p in ranked] == ["Heart Clinic", "City Hospital"]
    assert ranked[0]["matches_specialty"] is True


@pytest.mark.asyncio
async def test_nearby_returns_verified_doctors_and_places(client, monkeypatch):
    seen = {}

    def fake_fetch(lat, lng, radius_km):
        seen["coords"] = (lat, lng)
        return [{"id": "osm-node-1", "name": "Clinic", "kind": "clinic", "specialities": [], "latitude": 28.64,
                 "longitude": 77.22, "distance_km": 0}]

    monkeypatch.setattr(doctors_router, "fetch_osm_places", fake_fetch)
    res = await client.get("/api/doctors/nearby", params={"lat": 28.631512, "lng": 77.216734, "specialty": "Cardiologist"})
    assert res.status_code == 200
    body = res.json()
    assert body["verified_doctors"] and all(d["specialty"] == "Cardiologist" for d in body["verified_doctors"])
    assert body["nearby_places"][0]["distance_km"] > 0  # recomputed from the exact position
    assert seen["coords"] == (28.632, 77.217)  # only a rounded position is sent to the map provider


@pytest.mark.asyncio
async def test_nearby_rejects_unknown_specialty(client):
    res = await client.get("/api/doctors/nearby", params={"lat": 28.6, "lng": 77.2, "specialty": "Astrologer"})
    assert res.status_code == 422


@pytest.mark.asyncio
async def test_reports_require_auth(client):
    assert (await client.get("/api/reports")).status_code == 401
    assert (await client.get("/api/reports/trends")).status_code == 401


def test_photon_results_filtered_to_radius_and_named():
    from app.services.nearby_service import _from_photon

    feats = [
        {"geometry": {"coordinates": [77.217, 28.632]},
         "properties": {"name": "City Hospital", "osm_value": "hospital", "osm_type": "W", "osm_id": 5, "street": "Ring Rd"}},
        {"geometry": {"coordinates": [77.217, 28.633]}, "properties": {"name": "Clinic", "osm_value": "clinic"}},
        {"geometry": {"coordinates": [75.0, 27.8]}, "properties": {"name": "Far Clinic", "osm_value": "clinic"}},
    ]
    places = _from_photon(feats, 28.6315, 77.2167, 5)
    assert [p["name"] for p in places] == ["City Hospital"]
    assert places[0]["osm_url"] == "https://www.openstreetmap.org/way/5" and places[0]["address"] == "Ring Rd"
