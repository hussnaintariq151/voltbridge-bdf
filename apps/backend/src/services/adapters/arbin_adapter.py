from __future__ import annotations

import io
import shutil
import subprocess

import numpy as np
import polars as pl

from .canonical import build_canonical_df, repair_monotonic_time


def _read_arbin_via_mdbtools(file_path: str) -> tuple[pl.DataFrame, pl.DataFrame | None]:
    """Primary fast extractor using mdbtools (Linux / Docker / macOS / Windows with mdbtools)."""
    tables = subprocess.check_output(["mdb-tables", "-1", file_path]).decode().splitlines()
    normal_tbl = next((t for t in tables if "Normal_Table" in t), None)
    if not normal_tbl:
        raise ValueError(f"Channel_Normal_Table missing in {file_path}")

    raw_csv = subprocess.check_output(["mdb-export", file_path, normal_tbl])
    df_raw = pl.read_csv(io.BytesIO(raw_csv), infer_schema=False, truncate_ragged_lines=True)

    aux_tbl = next((t for t in tables if "Auxiliary_Table" in t), None)
    df_aux = None
    if aux_tbl:
        aux_csv = subprocess.check_output(["mdb-export", file_path, aux_tbl])
        if aux_csv.count(b"\n") > 1:
            df_aux = pl.read_csv(
                io.BytesIO(aux_csv), infer_schema=False, truncate_ragged_lines=True
            )
    return df_raw, df_aux


def _read_arbin_via_access_parser(file_path: str) -> tuple[pl.DataFrame, pl.DataFrame | None]:
    """Pure-Python cross-platform fallback for Windows environments without mdbtools."""
    from access_parser import AccessParser

    db = AccessParser(file_path)
    tables = list(db.catalog.keys())
    normal_tbl = next((t for t in tables if "Normal_Table" in t), None)
    if not normal_tbl:
        raise ValueError(f"Channel_Normal_Table missing in {file_path}")

    parsed_normal = db.parse_table(normal_tbl)
    df_raw = pl.DataFrame({k: [str(v) if v is not None else None for v in vals] for k, vals in parsed_normal.items()})

    aux_tbl = next((t for t in tables if "Auxiliary_Table" in t), None)
    df_aux = None
    if aux_tbl:
        try:
            parsed_aux = db.parse_table(aux_tbl)
            if parsed_aux and any(len(vals) > 0 for vals in parsed_aux.values()):
                df_aux = pl.DataFrame(
                    {k: [str(v) if v is not None else None for v in vals] for k, vals in parsed_aux.items()}
                )
        except Exception:
            df_aux = None

    return df_raw, df_aux


def parse_arbin(file_path: str) -> pl.DataFrame:
    """
    Cycler 3 Adapter (Locked v1): Arbin (.res) -> BDF-Aligned Canonical Polars Schema.
    Automatically uses mdbtools when available or pure-Python access-parser on Windows.
    """
    if shutil.which("mdb-tables") and shutil.which("mdb-export"):
        df_raw, df_aux = _read_arbin_via_mdbtools(file_path)
    else:
        df_raw, df_aux = _read_arbin_via_access_parser(file_path)

    df = (
        df_raw.select(
            [
                pl.col("Data_Point").cast(pl.Int64, strict=False).alias("_dp"),
                pl.col("Test_Time").cast(pl.Float64, strict=False).alias("test_time_s"),
                pl.col("Voltage").cast(pl.Float64, strict=False).alias("voltage_v"),
                pl.col("Current").cast(pl.Float64, strict=False).alias("current_a"),
                pl.col("Cycle_Index").cast(pl.Int32, strict=False).fill_null(0).alias("cycle_count"),
                pl.col("Step_Index").cast(pl.Int32, strict=False).fill_null(0).alias("step_count"),
            ]
        )
        .drop_nulls(subset=["_dp", "test_time_s", "voltage_v", "current_a"])
        .sort("_dp")
    )

    temp_joined = False
    if df_aux is not None and {"Data_Point", "Data_Type", "X"}.issubset(set(df_aux.columns)):
        df_t = (
            df_aux.select(
                [
                    pl.col("Data_Point").cast(pl.Int64, strict=False).alias("_dp"),
                    pl.col("Data_Type").cast(pl.Int32, strict=False).alias("_dtype"),
                    pl.col("X").cast(pl.Float64, strict=False).alias("temp_c"),
                ]
            )
            .filter(pl.col("_dtype") == 1)
            .group_by("_dp")
            .agg(pl.col("temp_c").first())
        )
        if len(df_t) > 0:
            df = df.join(df_t, on="_dp", how="left")
            temp_joined = True

    test_time_s = repair_monotonic_time(df["test_time_s"].to_numpy())
    if len(test_time_s) > 0:
        test_time_s = test_time_s - test_time_s[0]

    voltage_v = df["voltage_v"].to_numpy()
    current_a = df["current_a"].to_numpy()
    cycle_count = df["cycle_count"].to_numpy()
    step_count = df["step_count"].to_numpy()

    if temp_joined:
        temp_c = df["temp_c"].to_numpy()
        temp_c = np.where((temp_c >= -40.0) & (temp_c <= 120.0), temp_c, np.nan)
    else:
        temp_c = np.full(len(df), np.nan, dtype=np.float64)

    return build_canonical_df(test_time_s, voltage_v, current_a, cycle_count, step_count, temp_c)
