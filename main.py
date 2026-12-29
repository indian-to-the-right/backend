from fastapi import FastAPI

app = FastAPI()

@app.get("/status-check")
def status_check():
    return {"status": "ok"}