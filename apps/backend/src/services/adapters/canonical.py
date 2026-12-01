from __future__ import annotations

import numpy as np
import polars as pl

from src.config.settings import BDF_COLUMN_MAP


def unit_scale(unit_str: str, base: str) -> float:
    """Convert unit string (e.g., 'mA', 'uA', 'mV') into SI multiplier."""
    u = (unit_str or "").strip().lower().replace("µ", "u")
    if base == "A":
        if "ma" in u:
            return 1e-3
        if "ua" in u:
            return 1e-6
        if "na" in u:
            return 1e-9
        return 1.0
    if base == "V":
        if "mv" in u:
            return 1e-3
        if "uv" in u:
            return 1e-6
        return 1.0
    return 1.0


def repair_monotonic_time(t: np.ndarray) -> np.ndarray:
    """
    Repairs cycler checkpoint/resume negative time jumps (dt < 0) by shifting
    subsequent timestamps upward by abs(dt) while preserving true sampling intervals.
    """
    if len(t) < 2:
        return t
    dt = np.diff(t)
    neg_mask = dt < 0
    if not neg_mask.any():
        return t
    shifts = np.zeros(len(t), dtype=np.float64)
    shifts[1:] = np.where(neg_mask, -dt, 0.0)
    return t + np.cumsum(shifts)


def build_canonical_df(
    test_time_s: np.ndarray,
    voltage_v: np.ndarray,
    current_a: np.ndarray,
    cycle_count: np.ndarray,
    step_count: np.ndarray,
    temp_c: np.ndarray,
) -> pl.DataFrame:
    """
    Shared BDF-aligned canonical Polars DataFrame builder with dynamic relative deadband
    supporting everything from 50 uA coin cells to 200 A EV cells.
    """
    valid_mask = ~(np.isnan(test_time_s) | np.isnan(voltage_v) | np.isnan(current_a))
    if not valid_mask.all():
        test_time_s = test_time_s[valid_mask]
        voltage_v = voltage_v[valid_mask]
        current_a = current_a[valid_mask]
        cycle_count = cycle_count[valid_mask]
        step_count = step_count[valid_mask]
        temp_c = temp_c[valid_mask]

    test_time_s = repair_monotonic_time(test_time_s.astype(np.float64, copy=False))
    if len(test_time_s) > 0:
        test_time_s = test_time_s - test_time_s[0]

    max_abs_i = (
        float(np.nanmax(np.abs(current_a)))
        if len(current_a) > 0 and not np.all(np.isnan(current_a))
        else 0.0
    )
    deadband_a = max(1e-7, max_abs_i * 1e-4)

    step_type = np.where(
        current_a > deadband_a,
        "CHG",
        np.where(current_a < -deadband_a, "DCHG", "REST"),
    )

    return pl.DataFrame(
        {
            "test_time_s": pl.Series(test_time_s, dtype=pl.Float64),
            "voltage_v": pl.Series(voltage_v, dtype=pl.Float64),
            "current_a": pl.Series(current_a, dtype=pl.Float64),
            "cycle_count": pl.Series(cycle_count, dtype=pl.Int32),
            "step_count": pl.Series(step_count, dtype=pl.Int32),
            "temp_c": pl.Series(temp_c, dtype=pl.Float64).fill_nan(None),
            "step_type": pl.Series(step_type, dtype=pl.Utf8),
        }
    )


def to_bdf(
    df: pl.DataFrame,
    cell_id: str | None = None,
    file_name: str | None = None,
    vendor: str | None = None,
) -> pl.DataFrame:
    """Convert internal canonical Polars DataFrame into official BDF column headers."""
    cols = [c for c in BDF_COLUMN_MAP if c in df.columns]
    bdf_df = df.select(cols).rename({c: BDF_COLUMN_MAP[c] for c in cols})

    prefix_exprs = []
    prefix_names = []
    if cell_id is not None:
        prefix_exprs.append(pl.lit(cell_id).alias("Cell ID"))
        prefix_names.append("Cell ID")
    if file_name is not None:
        prefix_exprs.append(pl.lit(file_name).alias("Source File"))
        prefix_names.append("Source File")
    if vendor is not None:
        prefix_exprs.append(pl.lit(vendor).alias("Cycler Vendor"))
        prefix_names.append("Cycler Vendor")

    if prefix_exprs:
        return bdf_df.with_columns(prefix_exprs).select(prefix_names + list(bdf_df.columns))
    return bdf_df
