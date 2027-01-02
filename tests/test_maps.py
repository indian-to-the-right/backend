import json
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from main import app
from maps import GoogleMaps, get_maps

COORDINATE = {"latitude": 37.45, "longitude": 138.85}
PLACE = {
    "id": "park",
    "displayName": {"text": "海辺公園"},
    "location": COORDINATE,
    "attributions": [{"provider": "自治体", "providerUri": "https://example.com/park"}],
}


@pytest.fixture
def maps_client():
    def mock_provider(handler):
        def get_fake_maps():
            with httpx.Client(transport=httpx.MockTransport(handler)) as google:
                yield GoogleMaps(google, "map-test-key")

        app.dependency_overrides[get_maps] = get_fake_maps

    with TestClient(app) as client:
        identifier = uuid4().hex
        registration = client.post(
            "/v1/auth/register",
            json={
                "email": f"{identifier}@example.com",
                "handle": identifier[:24],
                "display_name": "デモテスト",
                "password": "example-test-password",
            },
        )
        assert registration.status_code == 201, registration.text
        client.headers["Authorization"] = (
            f"Bearer {registration.json()['access_token']}"
        )
        try:
            yield client, mock_provider
        finally:
            app.dependency_overrides.pop(get_maps, None)


def test_demo_flow_search_details_route_detour_and_recompute(maps_client):
    client, mock_provider = maps_client
    stop = {**PLACE, "id": "stop", "displayName": {"text": "喫茶店"}}
    visited = []

    def provider(request):
        assert request.headers["X-Goog-Api-Key"] == "map-test-key"
        mask = request.headers["X-Goog-FieldMask"]
        if request.url.path == "/v1/places/park":
            return httpx.Response(200, json=PLACE)
        body = json.loads(request.content)
        if request.url.path.endswith("places:searchText"):
            if "searchAlongRouteParameters" not in body:
                assert body["locationBias"]["circle"]["center"] == COORDINATE
                assert body["pageSize"] == 10
                return httpx.Response(200, json={"places": [PLACE]})
            assert body["routingParameters"]["origin"] == COORDINATE
            assert (
                body["searchAlongRouteParameters"]["polyline"]["encodedPolyline"]
                == "abcd"
            )
            assert "routingSummaries.legs.distanceMeters" in mask
            return httpx.Response(
                200,
                json={
                    "places": [stop, PLACE],
                    "routingSummaries": [{"legs": [{"distanceMeters": 3000}]}],
                },
            )
        assert request.url.path == "/directions/v2:computeRoutes"
        assert body["destination"] == {"placeId": "park"}
        assert body["travelMode"] == "DRIVE"
        assert body["routingPreference"] == "TRAFFIC_AWARE"
        assert body["optimizeWaypointOrder"] is False
        assert "routes.routeToken" in mask
        visited.append(body["intermediates"])
        leg = {"distanceMeters": 3000, "duration": "799.1s"}
        return httpx.Response(
            200,
            json={
                "routes": [
                    {
                        "polyline": {"encodedPolyline": "abcd"},
                        "distanceMeters": 3000,
                        "duration": "799.1s",
                        "routeToken": "test-navigation-token",
                        "legs": [leg] * (len(visited[-1]) + 1),
                        "warnings": ["山道"],
                    }
                ]
            },
        )

    mock_provider(provider)
    places = client.post(
        "/v1/places/search", json={"query": "公園", "near": COORDINATE}
    )
    assert places.status_code == 200, places.text
    [place] = places.json()["items"]
    assert "address" not in place
    assert client.get(f"/v1/places/{place['place_id']}").json() == place

    compute = {"origin": COORDINATE, "destination_place_id": place["place_id"]}
    direct = client.post("/v1/routes/compute", json=compute)
    assert direct.status_code == 200, direct.text
    assert direct.json()["legs"] == [
        {"to_place_id": "park", "distance_m": 3000, "duration_s": 800}
    ]
    assert direct.json()["warnings"] == ["山道"]

    detours = client.post(
        "/v1/routes/detours",
        json={
            "category": "restaurant",
            "current_location": COORDINATE,
            "remaining_polyline": direct.json()["encoded_polyline"],
        },
    )
    assert detours.status_code == 200, detours.text
    first, second = detours.json()["items"]
    assert first["distance_from_current_m"] == 3000
    assert second["distance_from_current_m"] is None
    assert "address" not in first["place"]

    reroute = client.post(
        "/v1/routes/compute",
        json={
            **compute,
            "stopover_place_ids": [first["place"]["place_id"], "stop2"],
        },
    )
    assert reroute.status_code == 200, reroute.text
    assert [leg["to_place_id"] for leg in reroute.json()["legs"]] == [
        "stop",
        "stop2",
        "park",
    ]
    assert visited == [
        [],
        [{"placeId": "stop", "via": False}, {"placeId": "stop2", "via": False}],
    ]
    assert reroute.headers["Cache-Control"] == "private, no-store"


@pytest.mark.parametrize(
    ("provider_status", "status", "code"),
    [
        (None, 504, "maps_timeout"),
        (404, 404, "not_found"),
        (503, 502, "maps_unavailable"),
    ],
)
def test_provider_failures_are_translated(maps_client, provider_status, status, code):
    client, mock_provider = maps_client

    def provider(request):
        if provider_status is None:
            raise httpx.ReadTimeout("provider details", request=request)
        return httpx.Response(provider_status, json={"error": "provider details"})

    mock_provider(provider)
    response = client.get("/v1/places/missing")
    assert response.status_code == status
    assert response.json()["code"] == code
    assert "provider details" not in response.text


def test_route_not_found_and_stopover_limit(maps_client):
    client, mock_provider = maps_client
    mock_provider(lambda _: httpx.Response(200, json={}))
    base = {"origin": COORDINATE, "destination_place_id": "park"}
    no_route = client.post("/v1/routes/compute", json=base)
    assert no_route.status_code == 422
    assert no_route.json()["code"] == "route_not_found"
    bad = client.post(
        "/v1/routes/compute",
        json={**base, "stopover_place_ids": ["a", "b", "c", "d", "e", "f"]},
    )
    assert bad.status_code == 422
    assert bad.json()["code"] == "validation_error"
    no_places = client.post("/v1/places/search", json={"query": "対象なし"})
    assert no_places.json() == {"items": []}
