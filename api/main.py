from fastapi import FastAPI, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from db import engine

app = FastAPI(title="Housekeeping Platform API")


@app.get("/api/v1/health")
def health(response: Response) -> dict[str, str]:
    # No login needed. Also checks that the database answers.
    try:
        with engine().connect() as c:
            c.execute(text("SELECT 1"))
    except SQLAlchemyError:
        response.status_code = 503
        return {"status": "db_down"}
    return {"status": "ok"}
