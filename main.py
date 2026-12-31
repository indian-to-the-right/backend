from fastapi import FastAPI
from routers.v1 import router

app = FastAPI()
app.include_router(router)
@app.get("/healthz")
def status_check():
    return {"status": "ok"}