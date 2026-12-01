from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, Query, UploadFile

from src.config.settings import settings
from src.controllers.cycler_controller import (
    compute_custom_dqdv,
    download_export,
    get_batch_analysis,
    ingest_uploaded_batch,
    load_demo_batch,
    recompute_batch_dcir,
)
from src.models.schemas import BatchAnalysisResponse, DqdvCurve, DqdvRequest

cycler_router = APIRouter(prefix="/api/v1", tags=["Cycler Ingestion & Analytics"])


@cycler_router.post("/batches/ingest", response_model=BatchAnalysisResponse)
async def ingest_batch_endpoint(
    files: Annotated[list[UploadFile], File(description="Mixed battery cycler files")],
    pulse_window_s: Annotated[float, Form(ge=0.1, le=120.0)] = settings.DEFAULT_PULSE_WINDOW_S,
    dqdv_v_step: Annotated[float, Form(ge=0.001, le=0.05)] = settings.DEFAULT_DQDV_V_STEP,
    append_to_batch_id: Annotated[str | None, Form()] = None,
    is_gzipped: Annotated[bool, Form()] = False,
    original_filename: Annotated[str | None, Form()] = None,
):
    return await ingest_uploaded_batch(
        files=files,
        pulse_window_s=pulse_window_s,
        dqdv_v_step=dqdv_v_step,
        append_to_batch_id=append_to_batch_id,
        is_gzipped=is_gzipped,
        original_filename=original_filename,
    )


@cycler_router.post("/batches/demo", response_model=BatchAnalysisResponse)
def demo_batch_endpoint(
    pulse_window_s: Annotated[float, Query(ge=0.1, le=120.0)] = settings.DEFAULT_PULSE_WINDOW_S,
    dqdv_v_step: Annotated[float, Query(ge=0.001, le=0.05)] = settings.DEFAULT_DQDV_V_STEP,
):
    return load_demo_batch(pulse_window_s=pulse_window_s, dqdv_v_step=dqdv_v_step)


@cycler_router.get("/batches/{batch_id}", response_model=BatchAnalysisResponse)
def get_batch_endpoint(batch_id: str):
    return get_batch_analysis(batch_id)


@cycler_router.patch("/batches/{batch_id}/dcir", response_model=BatchAnalysisResponse)
def update_pulse_window_endpoint(
    batch_id: str,
    pulse_window_s: Annotated[float, Query(ge=0.1, le=120.0)],
):
    return recompute_batch_dcir(batch_id=batch_id, pulse_window_s=pulse_window_s)


@cycler_router.post("/batches/{batch_id}/dqdv", response_model=list[DqdvCurve])
def custom_dqdv_endpoint(batch_id: str, req: DqdvRequest):
    return compute_custom_dqdv(batch_id=batch_id, req=req)


@cycler_router.get("/batches/{batch_id}/export/{fmt}")
def export_batch_endpoint(
    batch_id: str,
    fmt: Literal["parquet", "csv", "json"],
    cell_id: Annotated[str | None, Query(description="Optional single cell ID")] = None,
):
    return download_export(batch_id=batch_id, fmt=fmt, cell_id=cell_id)
