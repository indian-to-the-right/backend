from fastapi import APIRouter

from routers import me

# openapi.yaml の操作はすべてこのルーターに登録する
router = APIRouter(prefix="/v1")
router.include_router(me.router)
