import os

from fastapi import FastAPI, Response

app = FastAPI()


@app.get("/healthz")
def status_check(response: Response):
    if commit := os.getenv("RENDER_GIT_COMMIT"):
        response.headers["X-Commit-SHA"] = commit
    return {"status": "ok"}
