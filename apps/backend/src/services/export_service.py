from __future__ import annotations

import io
import json
import re

import polars as pl

from src.services.adapters.canonical import to_bdf
from src.services.batch_store import batch_store


def _safe_stem(name: str) -> str:
    stem = re.sub(r"\.[^.]+$", "", name)
    return re.sub(r"[^A-Za-z0-9._-]+", "_", stem).strip("_") or "cell"


def build_combined_bdf_frame(batch_id: str, cell_id: str | None = None) -> tuple[pl.DataFrame, str]:
    """
    Builds Official BDF DataFrame for either a single cell (strict 6-column BDF)
    or the entire mixed-vendor batch (with Cell ID, Source File, Cycler Vendor + official BDF headers).
    """
    summary = batch_store.load_summary(batch_id)

    if cell_id:
        cell = next((c for c in summary.cells if c.cell_id == cell_id), None)
        if cell is None:
            raise FileNotFoundError(f"Cell '{cell_id}' not found in batch '{batch_id}'.")
        df_canon = batch_store.load_canonical_df(batch_id, cell.cell_id)
        return to_bdf(df_canon), f"{_safe_stem(cell.file_name)}_bdf"

    frames: list[pl.DataFrame] = []
    for cell in summary.cells:
        df_canon = batch_store.load_canonical_df(batch_id, cell.cell_id)
        if len(summary.cells) == 1:
            frames.append(to_bdf(df_canon))
        else:
            frames.append(
                to_bdf(
                    df_canon,
                    cell_id=cell.cell_id,
                    file_name=cell.file_name,
                    vendor=cell.vendor,
                )
            )

    if not frames:
        raise ValueError("Batch contains no valid cells to export.")

    base_name = (
        f"{_safe_stem(summary.cells[0].file_name)}_bdf"
        if len(summary.cells) == 1
        else f"bdf_harmonized_{len(summary.cells)}cells_{batch_id[:8]}"
    )
    return pl.concat(frames, how="vertical_relaxed"), base_name


def export_bdf_parquet(batch_id: str, cell_id: str | None = None) -> tuple[bytes, str]:
    bdf_df, base_name = build_combined_bdf_frame(batch_id, cell_id=cell_id)
    buf = io.BytesIO()
    bdf_df.write_parquet(buf, compression="zstd")
    return buf.getvalue(), f"{base_name}.parquet"


def export_bdf_csv(batch_id: str, cell_id: str | None = None) -> tuple[bytes, str]:
    bdf_df, base_name = build_combined_bdf_frame(batch_id, cell_id=cell_id)
    buf = io.BytesIO()
    bdf_df.write_csv(buf)
    return buf.getvalue(), f"{base_name}.csv"


def export_summary_json(batch_id: str, cell_id: str | None = None) -> tuple[bytes, str]:
    summary = batch_store.load_summary(batch_id)
    payload = summary.model_dump()

    if cell_id:
        cell = next((c for c in payload["cells"] if c["cell_id"] == cell_id), None)
        if cell is None:
            raise FileNotFoundError(f"Cell '{cell_id}' not found in batch '{batch_id}'.")
        # Strip heavy point-by-point dQ/dV arrays if desired? Keep full reproducibility!
        single_payload = {
            "batch_id": summary.batch_id,
            "created_at": summary.created_at,
            "bdf_schema_version": summary.bdf_schema_version,
            "cell": cell,
        }
        fname = f"{_safe_stem(cell['file_name'])}_summary.json"
        return json.dumps(single_payload, indent=2).encode("utf-8"), fname

    export_doc = {
        "batch_id": payload["batch_id"],
        "created_at": payload["created_at"],
        "processing_ms": payload["processing_ms"],
        "bdf_schema_version": payload["bdf_schema_version"],
        "pulse_window_s": payload["pulse_window_s"],
        "total_files": payload["total_files"],
        "total_rows": payload["total_rows"],
        "cells": [
            {
                "cell_id": c["cell_id"],
                "file_name": c["file_name"],
                "vendor": c["vendor"],
                "vendor_brand": c["vendor_brand"],
                "row_count": c["row_count"],
                "total_cycles": c["total_cycles"],
                "metrics": c["metrics"],
                "cycle_kpis": c["cycle_kpis"],
                "dcir_points": c["dcir_points"],
            }
            for c in payload["cells"]
        ],
    }
    fname = f"bdf_summary_{len(payload['cells'])}cells_{batch_id[:8]}.json"
    return json.dumps(export_doc, indent=2).encode("utf-8"), fname
