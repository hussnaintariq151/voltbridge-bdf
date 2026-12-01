from __future__ import annotations

import polars as pl

from src.services.vendor_detector import detect_vendor

from .arbin_adapter import parse_arbin
from .bdf_adapter import parse_bdf
from .biologic_adapter import parse_biologic
from .canonical import build_canonical_df, repair_monotonic_time, to_bdf, unit_scale
from .maccor_adapter import parse_maccor
from .neware_adapter import parse_neware


def ingest_file(file_path: str) -> tuple[str, pl.DataFrame]:
    """Unified Lab-Core Router: detect_vendor -> appropriate 10% Adapter -> BDF Canonical DF."""
    vendor = detect_vendor(file_path)
    if vendor in ("NEWARE_NDA", "NEWARE_NDAX"):
        return vendor, parse_neware(file_path, vendor=vendor)
    if vendor in ("BIOLOGIC_MPR", "BIOLOGIC_MPT"):
        return vendor, parse_biologic(file_path, vendor=vendor)
    if vendor == "ARBIN_RES":
        return vendor, parse_arbin(file_path)
    if vendor == "MACCOR_TXT":
        return vendor, parse_maccor(file_path)
    if vendor in ("BDF_PARQUET", "BDF_CSV"):
        return vendor, parse_bdf(file_path, vendor=vendor)

    raise ValueError(f"Unsupported or unrecognized cycler format ({vendor}).")


__all__ = [
    "ingest_file",
    "parse_neware",
    "parse_biologic",
    "parse_arbin",
    "parse_maccor",
    "parse_bdf",
    "to_bdf",
    "build_canonical_df",
    "repair_monotonic_time",
    "unit_scale",
]
