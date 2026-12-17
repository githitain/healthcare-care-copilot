from contextlib import asynccontextmanager

from fastapi import FastAPI

from healthcare_care_copilot import __version__
from healthcare_care_copilot.api.v1.router import api_router
from healthcare_care_copilot.match.data_store import get_store
from healthcare_care_copilot.persistence.db import init_db
from healthcare_care_copilot.vectorstore.faiss_store import build_index


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    get_store()
    try:
        build_index()
    except Exception:
        pass
    yield


app = FastAPI(
    title="Healthcare Care Copilot API",
    version=__version__,
    description="Provider and facility match with geo, price, and care proposals.",
    lifespan=lifespan,
)

from healthcare_care_copilot.api.v1 import health as health_routes  # noqa: E402

app.include_router(health_routes.router)
app.include_router(api_router, prefix="/v1")


@app.get("/")
def root():
    return {"service": "healthcare-care-copilot", "version": __version__, "docs": "/docs"}