import os

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError

from api_errors import ApiError, api_error_response, validation_error_response
from routers.v1 import router

app = FastAPI()
app.include_router(router)
app.add_exception_handler(ApiError, api_error_response)
app.add_exception_handler(RequestValidationError, validation_error_response)


@app.middleware("http")
async def no_store_api_response(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/v1/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.get("/healthz")
def status_check(response: Response):
    if commit := os.getenv("RENDER_GIT_COMMIT"):
        response.headers["X-Commit-SHA"] = commit
    return {"status": "ok"}
