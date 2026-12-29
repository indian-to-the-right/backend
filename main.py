from fastapi import FastAPI

app = FastAPI()

@app.get("/healthz")
def status_check():
    return {"status": "ok"}