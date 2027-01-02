import os

from fastapi import FastAPI, Response

from routers.v1 import router

app = FastAPI()
app.include_router(router)


@app.get("/healthz")
def status_check(response: Response):
    if commit := os.getenv("RENDER_GIT_COMMIT"):
        response.headers["X-Commit-SHA"] = commit
    return {"status": "ok"}
