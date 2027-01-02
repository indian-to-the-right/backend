from typing import Annotated

from fastapi import APIRouter, Depends

from maps import (
    DetourInput,
    DetourList,
    GoogleMaps,
    Place,
    PlaceId,
    PlaceList,
    PlaceSearchInput,
    Route,
    RouteInput,
    get_maps,
)
from routers.auth import current_account

router = APIRouter(dependencies=[Depends(current_account)])
Maps = Annotated[GoogleMaps, Depends(get_maps)]


@router.post(
    "/places/search", operation_id="searchPlaces", response_model_exclude_none=True
)
def search_places(body: PlaceSearchInput, maps: Maps) -> PlaceList:
    return maps.search(body)


@router.get(
    "/places/{place_id}", operation_id="getPlace", response_model_exclude_none=True
)
def get_place(place_id: PlaceId, maps: Maps) -> Place:
    return maps.details(place_id)


@router.post("/routes/compute", operation_id="computeRoute")
def compute_route(body: RouteInput, maps: Maps) -> Route:
    return maps.compute_route(body)


@router.post("/routes/detours", operation_id="suggestDetours")
def suggest_detours(body: DetourInput, maps: Maps) -> DetourList:
    return maps.detours(body)
