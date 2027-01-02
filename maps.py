import os
import re
from decimal import ROUND_CEILING, Decimal
from typing import Annotated, Literal
from urllib.parse import quote

import httpx
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, ValidationError

from api_errors import ApiError

PLACES = "https://places.googleapis.com/v1/places"
ROUTES = "https://routes.googleapis.com/directions/v2:computeRoutes"
PLACE_FIELDS = ("id", "displayName", "formattedAddress", "location", "attributions")
ROUTE_FIELDS = (
    "routes.distanceMeters,routes.duration,routes.polyline.encodedPolyline,"
    "routes.legs.distanceMeters,routes.legs.duration,routes.routeToken,routes.warnings"
)
PlaceId = Annotated[str, Field(min_length=1)]
Polyline = Annotated[str, Field(min_length=4)]
Distance = Annotated[int, Field(ge=0)]

CATEGORY_LABELS = {
    "convenience_store": "コンビニ",
    "store": "店舗",
    "restaurant": "飲食店",
    "gas_station": "ガソリンスタンド",
}


class MapsModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class LatLng(MapsModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Attribution(MapsModel):
    provider: str
    uri: HttpUrl | None = Field(default=None, exclude_if=lambda value: value is None)


class Place(MapsModel):
    place_id: PlaceId
    name: str
    location: LatLng
    address: str | None = Field(default=None, exclude_if=lambda value: value is None)
    attributions: list[Attribution]


class PlaceSearchInput(MapsModel):
    query: str = Field(min_length=1, max_length=200, pattern=r"\S")
    near: LatLng = Field(default=None)
    limit: int = Field(default=10, ge=1, le=20)


class PlaceList(MapsModel):
    items: list[Place]


class RouteInput(MapsModel):
    origin: LatLng
    destination_place_id: PlaceId
    stopover_place_ids: list[PlaceId] = Field(default_factory=list, max_length=5)


class RouteLeg(MapsModel):
    to_place_id: PlaceId
    distance_m: Distance
    duration_s: Distance


class Route(MapsModel):
    travel_mode: Literal["DRIVE"] = "DRIVE"
    encoded_polyline: Polyline
    distance_m: Distance
    duration_s: Distance
    legs: list[RouteLeg]
    route_token: str = Field(min_length=1)
    warnings: list[str]


class DetourInput(MapsModel):
    current_location: LatLng
    remaining_polyline: Polyline
    category: Literal["convenience_store", "store", "restaurant", "gas_station"]
    limit: int = Field(default=10, ge=1, le=20)


class Detour(MapsModel):
    place: Place
    distance_from_current_m: Distance | None


class DetourList(MapsModel):
    items: list[Detour]


def maps_unavailable() -> ApiError:
    return ApiError(502, "maps_unavailable", "地図情報を取得できませんでした。")


def duration_seconds(duration: str) -> int:
    if not re.fullmatch(r"\d+(\.\d{1,9})?s", duration):
        raise ValueError("invalid provider duration")
    return int(Decimal(duration[:-1]).to_integral_value(rounding=ROUND_CEILING))


def to_place(data: dict) -> Place:
    attributions = [
        Attribution(provider=item["provider"], uri=item.get("providerUri"))
        for item in data.get("attributions", [])
    ]
    return Place(
        place_id=data["id"],
        name=data["displayName"]["text"],
        address=data.get("formattedAddress"),
        location=LatLng.model_validate(data["location"]),
        attributions=attributions,
    )


class GoogleMaps:
    def __init__(self, client: httpx.Client, api_key: str):
        self.client = client
        self.api_key = api_key

    def request(
        self, method: str, url: str, fields: str, *, body=None, detail=False
    ) -> dict:
        if not self.api_key:
            raise maps_unavailable()
        try:
            response = self.client.request(
                method,
                url,
                headers={
                    "X-Goog-Api-Key": self.api_key,
                    "X-Goog-FieldMask": fields,
                },
                json=body,
            )
            if detail and response.status_code == 404:
                raise ApiError(404, "not_found", "施設が見つかりません。")
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise TypeError("invalid provider response")
            return data
        except httpx.TimeoutException as exc:
            raise ApiError(
                504, "maps_timeout", "地図情報の取得がタイムアウトしました。"
            ) from exc
        except (httpx.HTTPError, TypeError, ValueError) as exc:
            raise maps_unavailable() from exc

    def search(self, query: PlaceSearchInput) -> PlaceList:
        body = {
            "textQuery": query.query,
            "pageSize": query.limit,
            "regionCode": "JP",
            "languageCode": "ja",
        }
        if query.near is not None:
            body["locationBias"] = {
                "circle": {"center": query.near.model_dump(), "radius": 20000.0}
            }
        data = self.request(
            "POST",
            f"{PLACES}:searchText",
            ",".join(f"places.{field}" for field in PLACE_FIELDS),
            body=body,
        )
        try:
            return PlaceList(
                items=[to_place(place) for place in data.get("places", [])][
                    : query.limit
                ]
            )
        except (AttributeError, KeyError, TypeError, ValidationError) as exc:
            raise maps_unavailable() from exc

    def details(self, place_id: PlaceId) -> Place:
        # Keep the user-supplied ID confined to a single provider path segment.
        if place_id in {".", ".."} or "/" in place_id or "\\" in place_id:
            raise ApiError(422, "validation_error", "施設IDを確認してください。")
        data = self.request(
            "GET",
            f"{PLACES}/{quote(place_id, safe='')}",
            ",".join(PLACE_FIELDS),
            detail=True,
        )
        try:
            return to_place(data)
        except (AttributeError, KeyError, TypeError, ValidationError) as exc:
            raise maps_unavailable() from exc

    def compute_route(self, query: RouteInput) -> Route:
        data = self.request(
            "POST",
            ROUTES,
            ROUTE_FIELDS,
            body={
                "origin": {"location": {"latLng": query.origin.model_dump()}},
                "destination": {"placeId": query.destination_place_id},
                "intermediates": [
                    {"placeId": place_id, "via": False}
                    for place_id in query.stopover_place_ids
                ],
                "travelMode": "DRIVE",
                "routingPreference": "TRAFFIC_AWARE",
                "optimizeWaypointOrder": False,
                "polylineEncoding": "ENCODED_POLYLINE",
                "languageCode": "ja",
            },
        )
        routes = data.get("routes", [])
        if routes == []:
            raise ApiError(422, "route_not_found", "経路が見つかりませんでした。")
        try:
            route = routes[0]
            stops = [*query.stopover_place_ids, query.destination_place_id]
            return Route(
                encoded_polyline=route["polyline"]["encodedPolyline"],
                distance_m=route.get("distanceMeters", 0),
                duration_s=duration_seconds(route["duration"]),
                legs=[
                    RouteLeg(
                        to_place_id=place_id,
                        distance_m=leg.get("distanceMeters", 0),
                        duration_s=duration_seconds(leg["duration"]),
                    )
                    for place_id, leg in zip(stops, route["legs"], strict=True)
                ],
                route_token=route["routeToken"],
                warnings=route.get("warnings", []),
            )
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise maps_unavailable() from exc

    def detours(self, query: DetourInput) -> DetourList:
        fields = [f"places.{field}" for field in PLACE_FIELDS]
        data = self.request(
            "POST",
            f"{PLACES}:searchText",
            ",".join([*fields, "routingSummaries.legs.distanceMeters"]),
            body={
                "textQuery": CATEGORY_LABELS[query.category],
                "includedType": query.category,
                "strictTypeFiltering": True,
                "pageSize": query.limit,
                "regionCode": "JP",
                "languageCode": "ja",
                "searchAlongRouteParameters": {
                    "polyline": {"encodedPolyline": query.remaining_polyline}
                },
                "routingParameters": {
                    "origin": query.current_location.model_dump(),
                    "travelMode": "DRIVE",
                    "routingPreference": "TRAFFIC_AWARE",
                },
            },
        )
        try:
            summaries = data.get("routingSummaries", [])
            items = []
            for index, place in enumerate(data.get("places", [])[: query.limit]):
                legs = (
                    summaries[index].get("legs", []) if index < len(summaries) else []
                )
                items.append(
                    Detour(
                        place=to_place(place),
                        distance_from_current_m=legs[0].get("distanceMeters", 0)
                        if legs
                        else None,
                    )
                )
            return DetourList(items=items)
        except (AttributeError, KeyError, TypeError, ValueError) as exc:
            raise maps_unavailable() from exc


def get_maps():
    with httpx.Client(timeout=httpx.Timeout(8.0, connect=3.0)) as client:
        yield GoogleMaps(client, os.getenv("GOOGLE_MAPS_SERVER_API_KEY", ""))
