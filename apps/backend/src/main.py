from __future__ import annotations

import uvicorn
from fastapi import FastAPI

from src.config.settings import BDF_SCHEMA_VERSION, settings
from src.middlewares import register_middlewares
from src.routes import cycler_router, health_router


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_NAME,
        version=BDF_SCHEMA_VERSION,
        description=(
            "Deterministic Multi-Vendor Battery Cycler Ingestion (Arbin, Neware, BioLogic, Maccor) "
            "-> Official BDF Harmonization, Trapezoidal Cycle KPIs, Pulse DCIR, and dQ/dV Engine."
        ),
    )
    register_middlewares(app)
    app.include_router(health_router)
    app.include_router(cycler_router)
    return app


app = create_app()

if __name__ == "__main__":
    uvicorn.run("src.main:app", host=settings.HOST, port=settings.PORT, reload=True)
