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

from api import admin, auth, guest, linens, logs, lost_found, minibar, photos, repairs, reports, tasks, website
from db import engine

logs.setup()
log = structlog.get_logger()

app = FastAPI(title="Housekeeping Platform API")
app.include_router(auth.router)
app.include_router(tasks.router)
app.include_router(admin.router)
app.include_router(photos.router)
app.include_router(lost_found.router)
app.include_router(repairs.router)
app.include_router(reports.router)
app.include_router(guest.router)
app.include_router(minibar.router)
app.include_router(linens.router)
app.include_router(website.router)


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


MAX_BODY = 64 * 1024  # no route takes more, except the photo upload (photos.MAX_PHOTO)
HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",  # the API only sends JSON
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def guard(request: Request, call_next):
    # CSRF: the browser says where a change came from. SameSite=strict alone lets a page on another
    # port or a sibling subdomain ("same-site") send our cookie, so only "same-origin" may change data.
    # No header (old browser, curl, tests) is let through: the cookie is still SameSite=strict.
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("sec-fetch-site", "same-origin") not in (
        "same-origin",
        "none",
    ):
        response = error(403, "CROSS_SITE", "This action must come from the app itself.")
    # ponytail: Content-Length only; a chunked body without it gets through. Cap at the proxy for that.
    elif int(request.headers.get("content-length") or 0) > (
        photos.MAX_PHOTO if request.method == "PUT" and "/photos/" in request.url.path else MAX_BODY
    ):
        response = error(413, "TOO_BIG", "The request is too big.")
    else:
        response = await call_next(request)
    response.headers.update(HEADERS)
    return response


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
