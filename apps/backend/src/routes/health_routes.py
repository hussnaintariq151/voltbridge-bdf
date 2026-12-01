from __future__ import annotations

from fastapi import APIRouter

from src.config.settings import BDF_SCHEMA_VERSION, VENDOR_METADATA, settings

health_router = APIRouter(tags=["Health"])


@health_router.get("/")
def root_status():
    return {
        "status": "online",
        "service": settings.APP_NAME,
        "bdf_schema_version": BDF_SCHEMA_VERSION,
        "docs_url": "/docs",
        "health_url": "/health",
    }


@health_router.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "bdf_schema_version": BDF_SCHEMA_VERSION,
        "supported_vendors": list(VENDOR_METADATA.keys()),
    }
