import time
import uuid
from http import HTTPStatus

import structlog
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from api import admin, auth, logs, tasks
from db import engine

logs.setup()
log = structlog.get_logger()

app = FastAPI(title="Housekeeping Platform API")
app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(admin.router)


def error(status: int, code: str, message: str, details: dict | None = None) -> JSONResponse:
    """The one error shape (API_SPEC §1.2)."""
    rid = structlog.contextvars.get_contextvars().get("request_id")
    body = {"code": code, "message": message, "details": details or {}, "request_id": rid}
    return JSONResponse(body, status_code=status)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    d = exc.detail
    if not isinstance(d, dict):
        d = {"code": HTTPStatus(exc.status_code).name, "message": str(d)}
    return error(exc.status_code, d["code"], d["message"])


@app.exception_handler(RequestValidationError)
async def bad_input(request: Request, exc: RequestValidationError):
    # Only where and why. Never the input itself: it may be a PIN or a password.
    errors = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
    return error(400, "BAD_INPUT", "Some fields are wrong.", {"errors": errors})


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
