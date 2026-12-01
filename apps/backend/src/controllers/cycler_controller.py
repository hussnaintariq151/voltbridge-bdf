from __future__ import annotations

import gzip
import os
import shutil
import tempfile
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import HTTPException, UploadFile
from fastapi.responses import Response

from src.config.settings import BDF_SCHEMA_VERSION, settings
from src.models.schemas import (
    BatchAnalysisResponse,
    CellAnalysis,
    DqdvCurve,
    DqdvRequest,
    RejectedFile,
)
from src.services.adapters import ingest_file
from src.services.analytics_engine import analyze_cell_dataframe, compute_dqdv
from src.services.batch_store import batch_store
from src.services.demo_service import write_demo_cycler_files
from src.services.export_service import (
    export_bdf_csv,
    export_bdf_parquet,
    export_summary_json,
)
from src.services.vendor_detector import detect_vendor


async def ingest_uploaded_batch(
    files: list[UploadFile],
    pulse_window_s: float = settings.DEFAULT_PULSE_WINDOW_S,
    dqdv_v_step: float = settings.DEFAULT_DQDV_V_STEP,
    append_to_batch_id: str | None = None,
    is_gzipped: bool = False,
    original_filename: str | None = None,
) -> BatchAnalysisResponse:
    if not files:
        raise HTTPException(status_code=400, detail="Please upload at least one cycler file.")

    if len(files) > settings.MAX_FILES_PER_BATCH:
        raise HTTPException(
            status_code=400,
            detail=f"Maximum {settings.MAX_FILES_PER_BATCH} files allowed per batch.",
        )

    t0 = time.perf_counter()

    existing_batch: BatchAnalysisResponse | None = None
    if append_to_batch_id:
        try:
            existing_batch = batch_store.load_summary(append_to_batch_id)
        except FileNotFoundError:
            existing_batch = None

    batch_id = existing_batch.batch_id if existing_batch else (append_to_batch_id or uuid.uuid4().hex[:12])
    batch_store.create_batch_dir(batch_id)

    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    cells: list[CellAnalysis] = list(existing_batch.cells) if existing_batch else []
    rejected: list[RejectedFile] = list(existing_batch.rejected_files) if existing_batch else []
    total_rows = existing_batch.total_rows if existing_batch else 0
    start_idx = len(cells) + 1

    tmp_dir = Path(tempfile.mkdtemp(prefix="voltbridge_upload_"))
    try:
        for offset, upload in enumerate(files):
            idx = start_idx + offset
            raw_name = (
                original_filename
                if (original_filename and len(files) == 1)
                else (upload.filename or f"channel_{idx}.dat")
            )
            orig_name = os.path.basename(raw_name)
            if orig_name.lower().endswith(".gz") and is_gzipped:
                orig_name = orig_name[:-3]

            raw_upload_path = tmp_dir / f"{idx:02d}_raw_{orig_name}"
            safe_path = tmp_dir / f"{idx:02d}_{orig_name}"

            size_written = 0
            with open(raw_upload_path, "wb") as out_f:
                while chunk := await upload.read(1024 * 1024):
                    size_written += len(chunk)
                    if size_written > max_bytes:
                        break
                    out_f.write(chunk)

            if size_written > max_bytes:
                rejected.append(
                    RejectedFile(
                        file_name=orig_name,
                        detected_vendor="OVERSIZED",
                        reason=f"Exceeds {settings.MAX_FILE_SIZE_MB} MB file size limit.",
                    )
                )
                continue

            # Transparently decompress client-side CompressionStream('gzip') payloads
            with open(raw_upload_path, "rb") as chk_f:
                magic2 = chk_f.read(2)

            if is_gzipped or (magic2 == b"\x1f\x8b" and not orig_name.lower().endswith(".gz")):
                try:
                    decomp_bytes = 0
                    with gzip.open(raw_upload_path, "rb") as gz_in, open(safe_path, "wb") as dec_out:
                        while dchunk := gz_in.read(1024 * 1024):
                            decomp_bytes += len(dchunk)
                            if decomp_bytes > max_bytes:
                                raise ValueError(
                                    f"Decompressed file exceeds {settings.MAX_FILE_SIZE_MB} MB."
                                )
                            dec_out.write(dchunk)
                except Exception as gz_exc:
                    rejected.append(
                        RejectedFile(
                            file_name=orig_name,
                            detected_vendor="CORRUPT_GZIP",
                            reason=f"Gzip decompression failed: {gz_exc}",
                        )
                    )
                    continue
            else:
                safe_path = raw_upload_path

            detected = detect_vendor(str(safe_path))
            if detected in ("UNKNOWN", "CORRUPT_ZIP"):
                rejected.append(
                    RejectedFile(
                        file_name=orig_name,
                        detected_vendor=detected,
                        reason="Unrecognized magic-byte signature or corrupted archive.",
                    )
                )
                continue

            try:
                vendor, df_canon = ingest_file(str(safe_path))
                if len(df_canon) < 2:
                    rejected.append(
                        RejectedFile(
                            file_name=orig_name,
                            detected_vendor=vendor,
                            reason="File contains fewer than 2 valid time-series points.",
                        )
                    )
                    continue

                cell_id = f"cell_{idx:02d}"
                batch_store.save_canonical_df(batch_id, cell_id, df_canon)
                analysis = analyze_cell_dataframe(
                    cell_id=cell_id,
                    file_name=orig_name,
                    vendor=vendor,
                    df=df_canon,
                    pulse_window_s=pulse_window_s,
                    dqdv_v_step=dqdv_v_step,
                )
                cells.append(analysis)
                total_rows += len(df_canon)
            except Exception as exc:
                rejected.append(
                    RejectedFile(
                        file_name=orig_name,
                        detected_vendor=detected,
                        reason=str(exc),
                    )
                )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    if not cells:
        reasons = "; ".join(f"{r.file_name} ({r.reason})" for r in rejected)
        raise HTTPException(
            status_code=400,
            detail=f"No valid battery cycler files could be parsed: {reasons}",
        )

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    response = BatchAnalysisResponse(
        batch_id=batch_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        processing_ms=elapsed_ms,
        bdf_schema_version=BDF_SCHEMA_VERSION,
        pulse_window_s=pulse_window_s,
        dqdv_v_step=dqdv_v_step,
        total_files=len(cells),
        total_rows=total_rows,
        cells=cells,
        rejected_files=rejected,
    )
    batch_store.save_summary(response)
    return response


def _populate_demo_into_batch_id(
    batch_id: str,
    pulse_window_s: float = settings.DEFAULT_PULSE_WINDOW_S,
    dqdv_v_step: float = settings.DEFAULT_DQDV_V_STEP,
) -> BatchAnalysisResponse:
    t0 = time.perf_counter()
    batch_store.create_batch_dir(batch_id)

    tmp_dir = Path(tempfile.mkdtemp(prefix="voltbridge_demo_"))
    cells: list[CellAnalysis] = []
    total_rows = 0

    try:
        demo_specs = write_demo_cycler_files(tmp_dir)
        for idx, (path, display_name, vendor_override) in enumerate(demo_specs, start=1):
            detected_vendor, df_canon = ingest_file(str(path))
            final_vendor = vendor_override or detected_vendor
            cell_id = f"cell_{idx:02d}"
            batch_store.save_canonical_df(batch_id, cell_id, df_canon)
            analysis = analyze_cell_dataframe(
                cell_id=cell_id,
                file_name=display_name,
                vendor=final_vendor,
                df=df_canon,
                pulse_window_s=pulse_window_s,
                dqdv_v_step=dqdv_v_step,
            )
            cells.append(analysis)
            total_rows += len(df_canon)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    response = BatchAnalysisResponse(
        batch_id=batch_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        processing_ms=elapsed_ms,
        bdf_schema_version=BDF_SCHEMA_VERSION,
        pulse_window_s=pulse_window_s,
        dqdv_v_step=dqdv_v_step,
        total_files=len(cells),
        total_rows=total_rows,
        cells=cells,
        rejected_files=[],
    )
    batch_store.save_summary(response)
    return response


def _ensure_batch_available(batch_id: str) -> BatchAnalysisResponse:
    """Loads batch summary, transparently regenerating deterministic demo batches on serverless cold starts."""
    try:
        return batch_store.load_summary(batch_id)
    except FileNotFoundError:
        if batch_id.startswith("demo_"):
            return _populate_demo_into_batch_id(batch_id)
        raise


def load_demo_batch(
    pulse_window_s: float = settings.DEFAULT_PULSE_WINDOW_S,
    dqdv_v_step: float = settings.DEFAULT_DQDV_V_STEP,
) -> BatchAnalysisResponse:
    batch_id = f"demo_{uuid.uuid4().hex[:8]}"
    return _populate_demo_into_batch_id(
        batch_id=batch_id,
        pulse_window_s=pulse_window_s,
        dqdv_v_step=dqdv_v_step,
    )


def get_batch_analysis(batch_id: str) -> BatchAnalysisResponse:
    return _ensure_batch_available(batch_id)


def recompute_batch_dcir(batch_id: str, pulse_window_s: float) -> BatchAnalysisResponse:
    t0 = time.perf_counter()
    existing = _ensure_batch_available(batch_id)
    updated_cells: list[CellAnalysis] = []

    for cell in existing.cells:
        df_canon = batch_store.load_canonical_df(batch_id, cell.cell_id)
        updated = analyze_cell_dataframe(
            cell_id=cell.cell_id,
            file_name=cell.file_name,
            vendor=cell.vendor,
            df=df_canon,
            pulse_window_s=pulse_window_s,
            dqdv_v_step=existing.dqdv_v_step,
        )
        updated_cells.append(updated)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    refreshed = BatchAnalysisResponse(
        batch_id=existing.batch_id,
        created_at=existing.created_at,
        processing_ms=elapsed_ms,
        bdf_schema_version=existing.bdf_schema_version,
        pulse_window_s=pulse_window_s,
        dqdv_v_step=existing.dqdv_v_step,
        total_files=len(updated_cells),
        total_rows=existing.total_rows,
        cells=updated_cells,
        rejected_files=existing.rejected_files,
    )
    batch_store.save_summary(refreshed)
    return refreshed


def compute_custom_dqdv(batch_id: str, req: DqdvRequest) -> list[DqdvCurve]:
    summary = _ensure_batch_available(batch_id)
    cell = next((c for c in summary.cells if c.cell_id == req.cell_id), None)
    if cell is None:
        raise HTTPException(status_code=404, detail=f"Cell '{req.cell_id}' not found.")

    df_canon = batch_store.load_canonical_df(batch_id, req.cell_id)
    curves: list[DqdvCurve] = []

    for cyc in req.cycles:
        vg, dq = compute_dqdv(
            df_canon,
            cycle_num=cyc,
            step_type=req.direction,
            v_step=req.v_step,
        )
        if len(vg) > 0:
            curves.append(
                DqdvCurve(
                    cell_id=cell.cell_id,
                    file_name=cell.file_name,
                    cycle_count=cyc,
                    direction=req.direction,
                    voltage_v=[round(float(x), 5) for x in vg],
                    dqdv_ah_v=[round(float(x), 6) for x in dq],
                    dqdv_mah_v=[round(float(x * 1000.0), 3) for x in dq],
                )
            )
    return curves


def download_export(
    batch_id: str,
    fmt: Literal["parquet", "csv", "json"],
    cell_id: str | None = None,
) -> Response:
    _ensure_batch_available(batch_id)
    if fmt == "parquet":
        data, filename = export_bdf_parquet(batch_id, cell_id=cell_id)
        media_type = "application/vnd.apache.parquet"
    elif fmt == "csv":
        data, filename = export_bdf_csv(batch_id, cell_id=cell_id)
        media_type = "text/csv; charset=utf-8"
    elif fmt == "json":
        data, filename = export_summary_json(batch_id, cell_id=cell_id)
        media_type = "application/json; charset=utf-8"
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")

    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
