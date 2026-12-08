from fastapi import FastAPI

app = FastAPI(title="Housekeeping Platform API")


@app.get("/api/v1/health")
def health() -> dict[str, str]:
    # No login needed. The database check is added in P1-T04.
    return {"status": "ok"}
