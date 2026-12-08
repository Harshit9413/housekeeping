import time
import uuid

import structlog
from fastapi import FastAPI, Request, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from api import logs
from db import engine

logs.setup()
log = structlog.get_logger()

app = FastAPI(title="Housekeeping Platform API")


@app.middleware("http")
async def request_id(request: Request, call_next):
    # One ID per call: in every log line of the call and in the X-Request-ID header (API_SPEC §1.1).
    rid = str(uuid.uuid4())
    start = time.perf_counter()
    with structlog.contextvars.bound_contextvars(request_id=rid):
        response = await call_next(request)
        log.info(
            "request",
            method=request.method,
            path=request.url.path,  # no query string: it may hold personal data
            status=response.status_code,
            ms=round((time.perf_counter() - start) * 1000, 1),
        )
    response.headers["X-Request-ID"] = rid
    return response


@app.get("/api/v1/health")
def health(response: Response) -> dict[str, str]:
    # No login needed. Also checks that the database answers.
    try:
        with engine().connect() as c:
            c.execute(text("SELECT 1"))
    except SQLAlchemyError:
        log.warning("health_db_down")
        response.status_code = 503
        return {"status": "db_down"}
    return {"status": "ok"}
