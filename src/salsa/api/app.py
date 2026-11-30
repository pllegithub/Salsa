"""The FastAPI app and its Lambda handler.

Run locally with `uvicorn salsa.api.app:app`; on Lambda, `handler` adapts function URL events
to the app through Mangum.
"""

from fastapi import FastAPI
from mangum import Mangum

from salsa.service.health import DatabaseHealth, fetch_database_health

app = FastAPI(title="Salsa API")


@app.get("/api/health")
def health() -> DatabaseHealth:
    return fetch_database_health()


handler = Mangum(app, lifespan="off")
