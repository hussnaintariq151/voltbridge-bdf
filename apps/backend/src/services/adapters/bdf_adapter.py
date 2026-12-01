from __future__ import annotations

import numpy as np
import polars as pl

from .canonical import build_canonical_df


def parse_bdf(file_path: str, vendor: str = "BDF_PARQUET") -> pl.DataFrame:
    """Round-trip adapter for exported Official BDF Parquet and CSV files."""
    if vendor == "BDF_PARQUET" or file_path.lower().endswith(".parquet"):
        df_raw = pl.read_parquet(file_path)
    else:
        df_raw = pl.read_csv(file_path, ignore_errors=True, truncate_ragged_lines=True)

    col_lookup = {c.strip().lower(): c for c in df_raw.columns}

    def pick(*names: str) -> str | None:
        for n in names:
            if n in col_lookup:
                return col_lookup[n]
        return None

    t_col = pick("test time / s", "test_time_s")
    v_col = pick("voltage / v", "voltage_v")
    i_col = pick("current / a", "current_a")
    cyc_col = pick("cycle count", "cycle_count")
    stp_col = pick("step count", "step_count")
    tmp_col = pick("ambient temperature / degc", "temp_c")

    if not t_col or not v_col or not i_col:
        raise ValueError("Invalid BDF file: required BDF columns missing.")

    test_time_s = df_raw[t_col].cast(pl.Float64, strict=False).to_numpy()
    voltage_v = df_raw[v_col].cast(pl.Float64, strict=False).to_numpy()
    current_a = df_raw[i_col].cast(pl.Float64, strict=False).to_numpy()
    cycle_count = (
        df_raw[cyc_col].cast(pl.Int32, strict=False).fill_null(0).to_numpy()
        if cyc_col
        else np.zeros(len(df_raw), dtype=np.int32)
    )
    step_count = (
        df_raw[stp_col].cast(pl.Int32, strict=False).fill_null(0).to_numpy()
        if stp_col
        else np.zeros(len(df_raw), dtype=np.int32)
    )
    if tmp_col:
        temp_c = df_raw[tmp_col].cast(pl.Float64, strict=False).to_numpy()
        temp_c = np.where((temp_c >= -40.0) & (temp_c <= 120.0), temp_c, np.nan)
    else:
        temp_c = np.full(len(df_raw), np.nan, dtype=np.float64)

    return build_canonical_df(test_time_s, voltage_v, current_a, cycle_count, step_count, temp_c)
