from fastapi import APIRouter

from routers.auth import router as auth_router
from routers.maps import router as maps_router

router = APIRouter(prefix="/v1")
router.include_router(auth_router)
router.include_router(maps_router)
