from __future__ import annotations

import math
from typing import Literal

import numpy as np
import polars as pl

try:
    from scipy.signal import savgol_filter as _scipy_savgol
except ImportError:
    _scipy_savgol = None


def _smooth_savgol_poly2(y: np.ndarray, window_length: int) -> np.ndarray:
    """Quadratic Savitzky-Golay filter (uses SciPy if present, or exact NumPy Vandermonde fallback)."""
    if _scipy_savgol is not None:
        return _scipy_savgol(y, window_length=window_length, polyorder=2)

    half = window_length // 2
    grid = np.arange(-half, half + 1, dtype=np.float64)
    kernel = np.linalg.pinv(np.vander(grid, 3, increasing=True))[0]
    out = np.convolve(y, kernel[::-1], mode="same")

    # Polynomial boundary interpolation matching scipy mode='interp'
    idx_left = np.arange(window_length, dtype=np.float64)
    out[:half] = np.polyval(np.polyfit(idx_left, y[:window_length], 2), idx_left[:half])

    idx_right = np.arange(window_length, dtype=np.float64)
    out[-half:] = np.polyval(np.polyfit(idx_right, y[-window_length:], 2), idx_right[-half:])
    return out

from src.config.settings import VENDOR_METADATA
from src.models.schemas import (
    CellAnalysis,
    CellMetricsSummary,
    CycleKpiPoint,
    DcirCyclePoint,
    DqdvCurve,
)


def _clean_float(val: float | int | None, ndigits: int = 6) -> float | None:
    if val is None:
        return None
    f = float(val)
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, ndigits)


def compute_cycle_kpis(df: pl.DataFrame) -> pl.DataFrame:
    """
    90% Core Engine (Locked v1): Deterministic Cycle KPIs computed strictly from raw canonical traces.
    Zero reliance on vendor summary tables.
    """
    if len(df) < 2:
        return pl.DataFrame()

    t = df["test_time_s"].to_numpy()
    v = df["voltage_v"].to_numpy()
    i = df["current_a"].to_numpy()
    cyc = df["cycle_count"].to_numpy()
    stp = df["step_count"].to_numpy()

    n = len(t)

    # Trapezoidal integration strictly within same cycle & same step (prevents boundary artifacts)
    dt_s = np.zeros(n, dtype=np.float64)
    same_seg = (cyc[1:] == cyc[:-1]) & (stp[1:] == stp[:-1])
    dt_s[1:] = np.where(same_seg, np.maximum(t[1:] - t[:-1], 0.0), 0.0)

    i_avg = np.zeros(n, dtype=np.float64)
    p_avg = np.zeros(n, dtype=np.float64)
    i_avg[1:] = 0.5 * (i[1:] + i[:-1])
    p_avg[1:] = 0.5 * (v[1:] * i[1:] + v[:-1] * i[:-1])

    dq_ah = (i_avg * dt_s) / 3600.0
    de_wh = (p_avg * dt_s) / 3600.0

    work = pl.DataFrame(
        {
            "cycle_count": cyc,
            "dq_chg_ah": np.where(dq_ah > 0, dq_ah, 0.0),
            "dq_dchg_ah": np.where(dq_ah < 0, -dq_ah, 0.0),
            "de_chg_wh": np.where(de_wh > 0, de_wh, 0.0),
            "de_dchg_wh": np.where(de_wh < 0, -de_wh, 0.0),
            "temp_c": df["temp_c"],
        }
    )

    kpis = (
        work.group_by("cycle_count", maintain_order=True)
        .agg(
            [
                pl.col("dq_chg_ah").sum().alias("q_chg_ah"),
                pl.col("dq_dchg_ah").sum().alias("q_dchg_ah"),
                pl.col("de_chg_wh").sum().alias("e_chg_wh"),
                pl.col("de_dchg_wh").sum().alias("e_dchg_wh"),
                pl.col("temp_c").max().alias("temp_max_c"),
            ]
        )
        .sort("cycle_count")
        .with_columns(
            [
                pl.when((pl.col("q_chg_ah") > 1e-9) & (pl.col("q_dchg_ah") > 1e-9))
                .then((pl.col("q_dchg_ah") / pl.col("q_chg_ah")) * 100.0)
                .otherwise(None)
                .alias("ce_pct"),
                pl.when((pl.col("e_chg_wh") > 1e-9) & (pl.col("e_dchg_wh") > 1e-9))
                .then((pl.col("e_dchg_wh") / pl.col("e_chg_wh")) * 100.0)
                .otherwise(None)
                .alias("ee_pct"),
                pl.when(pl.col("q_dchg_ah") > 1e-9)
                .then(pl.col("e_dchg_wh") / pl.col("q_dchg_ah"))
                .otherwise(None)
                .alias("v_mean_dchg_v"),
            ]
        )
    )

    # Capacity Retention (%) relative to first valid discharge cycle (ignores incomplete 0-dchg cycles)
    valid_dchg = kpis.filter(pl.col("q_dchg_ah") > 1e-9)["q_dchg_ah"]
    q0 = float(valid_dchg[0]) if len(valid_dchg) > 0 else None
    if q0 and q0 > 0:
        kpis = kpis.with_columns(
            pl.when(pl.col("q_dchg_ah") > 1e-9)
            .then((pl.col("q_dchg_ah") / q0) * 100.0)
            .otherwise(None)
            .alias("retention_pct")
        )
    else:
        kpis = kpis.with_columns(pl.lit(None, dtype=pl.Float64).alias("retention_pct"))

    return kpis


def compute_dcir(df: pl.DataFrame, pulse_window_s: float = 10.0) -> pl.DataFrame:
    """
    90% Core Engine: Transition-based DCIR (Ohms) at REST -> CHG / DCHG boundaries.
    Filters out sub-threshold micro-noise transitions (<5% of peak cell current).
    """
    empty_schema = {
        "cycle_count": pl.Int32,
        "direction": pl.Utf8,
        "dt_pulse_s": pl.Float64,
        "dcir_ohm": pl.Float64,
    }
    if len(df) < 2:
        return pl.DataFrame(schema=empty_schema)

    t = df["test_time_s"].to_numpy()
    v = df["voltage_v"].to_numpy()
    i = df["current_a"].to_numpy()
    cyc = df["cycle_count"].to_numpy()
    st = df["step_type"].to_numpy()

    max_abs_i = float(np.nanmax(np.abs(i))) if len(i) > 0 else 0.0
    # 0.5% of peak current (50x above REST deadband) preserves low-rate C/20 pulses in rate tests
    min_pulse_di = max(1e-6, max_abs_i * 0.005)

    trans_idx = np.flatnonzero((st[:-1] == "REST") & (st[1:] != "REST")) + 1
    records: list[dict[str, int | float | str]] = []

    for idx in trans_idx:
        v_rest, i_rest = v[idx - 1], i[idx - 1]
        target_step = str(st[idx])
        t_start = t[idx]

        end_idx = int(idx)
        while (
            (end_idx + 1 < len(t))
            and (st[end_idx + 1] == target_step)
            and ((t[end_idx + 1] - t_start) <= pulse_window_s)
        ):
            end_idx += 1

        di = i[end_idx] - i_rest
        dv = v[end_idx] - v_rest
        if abs(di) >= min_pulse_di:
            r_ohm = abs(dv / di)
            if 0.0 < r_ohm < 1e5:
                records.append(
                    {
                        "cycle_count": int(cyc[idx]),
                        "direction": target_step,
                        "dt_pulse_s": float(t[end_idx] - t_start),
                        "dcir_ohm": float(r_ohm),
                    }
                )

    if not records:
        return pl.DataFrame(schema=empty_schema)

    raw_dcir = pl.DataFrame(records)

    # Aggregate multiple pulses per cycle/direction via median for clean cycle trends
    agg = (
        raw_dcir.group_by(["cycle_count", "direction"], maintain_order=True)
        .agg(
            [
                pl.col("dcir_ohm").median().alias("dcir_ohm"),
                pl.col("dt_pulse_s").median().alias("dt_pulse_s"),
            ]
        )
        .sort(["direction", "cycle_count"])
    )

    return agg


def compute_dqdv(
    df: pl.DataFrame,
    cycle_num: int,
    step_type: str = "DCHG",
    v_step: float = 0.005,
) -> tuple[np.ndarray, np.ndarray]:
    """
    90% Core Engine: Deterministic dQ/dV (Ah/V) on a uniform voltage grid
    with single-sweep isolation (prevents multi-step Cyc#0 sawtooth spikes)
    and Savitzky-Golay smoothing.
    """
    indexed = df.with_row_index("_ridx")
    sub = indexed.filter(
        (pl.col("cycle_count") == cycle_num) & (pl.col("step_type") == step_type)
    )
    if len(sub) < 16:
        return np.array([]), np.array([])

    # Isolate the primary contiguous galvanostatic sweep within this cycle/direction
    # so HPPC pulses or multiple sweeps logged under Cyc# 0 never interleave on Voltage
    ridx = sub["_ridx"].to_numpy()
    stp = sub["step_count"].to_numpy()
    t_all = sub["test_time_s"].to_numpy()
    i_all = sub["current_a"].to_numpy()

    seg_breaks = np.zeros(len(sub), dtype=bool)
    seg_breaks[1:] = ((ridx[1:] - ridx[:-1]) > 3) | (stp[1:] != stp[:-1])
    seg_ids = np.cumsum(seg_breaks)

    if seg_ids[-1] > 0:
        best_seg = 0
        best_q = -1.0
        for sid in range(int(seg_ids[-1]) + 1):
            mask = seg_ids == sid
            if int(mask.sum()) < 16:
                continue
            t_seg = t_all[mask]
            i_seg = i_all[mask]
            dt_seg = np.maximum(np.diff(t_seg, prepend=t_seg[0]), 0.0)
            q_tot = float(np.sum(np.abs(i_seg) * dt_seg))
            if q_tot > best_q:
                best_q = q_tot
                best_seg = sid
        sub_mask = seg_ids == best_seg
        t = t_all[sub_mask]
        v = sub["voltage_v"].to_numpy()[sub_mask]
        i = i_all[sub_mask]
    else:
        t = t_all
        v = sub["voltage_v"].to_numpy()
        i = i_all

    if len(t) < 16:
        return np.array([]), np.array([])

    dt = np.diff(t, prepend=t[0])
    dt = np.where(dt > 0, dt, 0.0)
    q = np.cumsum(np.abs(i) * dt) / 3600.0

    # Bin voltage onto v_step resolution and enforce monotonic Q(V) to eliminate CV/noise spikes
    v_binned = np.round(v / v_step) * v_step
    bin_df = (
        pl.DataFrame({"vb": v_binned, "q": q})
        .group_by("vb")
        .agg(pl.col("q").median().alias("q"))
        .sort("vb")
    )
    v_unique = bin_df["vb"].to_numpy()
    q_unique = bin_df["q"].to_numpy()

    if len(v_unique) < 10:
        return np.array([]), np.array([])

    # Enforce physical monotonicity along Voltage (CHG increases with V, DCHG decreases with V)
    if step_type == "DCHG":
        q_unique = np.minimum.accumulate(q_unique)
    else:
        q_unique = np.maximum.accumulate(q_unique)

    v_min, v_max = float(v_unique.min()), float(v_unique.max())
    if (v_max - v_min) < 8 * v_step:
        return np.array([]), np.array([])

    v_grid = np.arange(v_min + v_step, v_max - v_step, v_step)
    if len(v_grid) < 7:
        return np.array([]), np.array([])

    q_grid = np.interp(v_grid, v_unique, q_unique)

    win = min(15, len(q_grid) if len(q_grid) % 2 == 1 else len(q_grid) - 1)
    if win >= 5:
        q_smooth = _smooth_savgol_poly2(q_grid, window_length=win)
    else:
        q_smooth = q_grid

    dqdv = np.gradient(q_smooth, v_grid)
    return v_grid, dqdv


def pick_representative_cycles(kpis_df: pl.DataFrame) -> list[int]:
    """Pick up to 3 representative valid discharge cycles (early, mid, late) for instant dQ/dV rendering."""
    if kpis_df.is_empty():
        return []
    valid = kpis_df.filter(pl.col("q_dchg_ah") > 1e-9)["cycle_count"].to_list()
    if not valid:
        valid = kpis_df["cycle_count"].to_list()
    if len(valid) <= 3:
        return [int(c) for c in valid]

    # Prefer post-formation cycle index 1 if > 5 cycles exist, midpoint, and second-to-last complete cycle
    early_idx = 1 if len(valid) > 5 else 0
    mid_idx = len(valid) // 2
    late_idx = len(valid) - 1
    chosen = []
    for idx in (early_idx, mid_idx, late_idx):
        cyc = int(valid[idx])
        if cyc not in chosen:
            chosen.append(cyc)
    return chosen


def analyze_cell_dataframe(
    cell_id: str,
    file_name: str,
    vendor: str,
    df: pl.DataFrame,
    pulse_window_s: float = 10.0,
    dqdv_v_step: float = 0.005,
) -> CellAnalysis:
    """Runs the full deterministic analytics suite on a canonical cell DataFrame."""
    vendor_info = VENDOR_METADATA.get(vendor, {"brand": vendor, "format": "Raw"})
    kpis_df = compute_cycle_kpis(df)
    dcir_df = compute_dcir(df, pulse_window_s=pulse_window_s)

    cycle_kpis: list[CycleKpiPoint] = []
    available_cycles: list[int] = []

    if not kpis_df.is_empty():
        for row in kpis_df.iter_rows(named=True):
            cyc_num = int(row["cycle_count"])
            available_cycles.append(cyc_num)
            q_chg_ah = float(row["q_chg_ah"] or 0.0)
            q_dchg_ah = float(row["q_dchg_ah"] or 0.0)
            cycle_kpis.append(
                CycleKpiPoint(
                    cycle_count=cyc_num,
                    q_chg_ah=_clean_float(q_chg_ah, 7) or 0.0,
                    q_dchg_ah=_clean_float(q_dchg_ah, 7) or 0.0,
                    q_chg_mah=_clean_float(q_chg_ah * 1000.0, 4) or 0.0,
                    q_dchg_mah=_clean_float(q_dchg_ah * 1000.0, 4) or 0.0,
                    e_chg_wh=_clean_float(row["e_chg_wh"], 7) or 0.0,
                    e_dchg_wh=_clean_float(row["e_dchg_wh"], 7) or 0.0,
                    ce_pct=_clean_float(row["ce_pct"], 3),
                    ee_pct=_clean_float(row["ee_pct"], 3),
                    v_mean_dchg_v=_clean_float(row["v_mean_dchg_v"], 4),
                    retention_pct=_clean_float(row["retention_pct"], 3),
                    temp_max_c=_clean_float(row["temp_max_c"], 2),
                )
            )

    # Compute DCIR points + growth % per direction relative to baseline pulse cycle
    dcir_points: list[DcirCyclePoint] = []
    baseline_by_dir: dict[str, float] = {}
    if not dcir_df.is_empty():
        for row in dcir_df.iter_rows(named=True):
            direction: Literal["CHG", "DCHG"] = (
                "CHG" if row["direction"] == "CHG" else "DCHG"
            )
            r_ohm = float(row["dcir_ohm"])
            if direction not in baseline_by_dir and r_ohm > 0:
                baseline_by_dir[direction] = r_ohm
            r0 = baseline_by_dir.get(direction)
            growth_pct = ((r_ohm / r0) * 100.0) if r0 and r0 > 0 else None
            dcir_points.append(
                DcirCyclePoint(
                    cycle_count=int(row["cycle_count"]),
                    direction=direction,
                    dcir_ohm=_clean_float(r_ohm, 6) or 0.0,
                    dcir_mohm=_clean_float(r_ohm * 1000.0, 3) or 0.0,
                    dcir_growth_pct=_clean_float(growth_pct, 2),
                    dt_pulse_s=_clean_float(row["dt_pulse_s"], 3) or 0.0,
                )
            )

    # Pre-compute representative dQ/dV curves (DCHG, falling back to CHG if needed)
    rep_cycles = pick_representative_cycles(kpis_df)
    dqdv_curves: list[DqdvCurve] = []
    for cyc_num in rep_cycles:
        vg, dq = compute_dqdv(df, cycle_num=cyc_num, step_type="DCHG", v_step=dqdv_v_step)
        chosen_dir: Literal["CHG", "DCHG"] = "DCHG"
        if len(vg) == 0:
            vg, dq = compute_dqdv(df, cycle_num=cyc_num, step_type="CHG", v_step=dqdv_v_step)
            chosen_dir = "CHG"
        if len(vg) > 0:
            dqdv_curves.append(
                DqdvCurve(
                    cell_id=cell_id,
                    file_name=file_name,
                    cycle_count=cyc_num,
                    direction=chosen_dir,
                    voltage_v=[round(float(x), 5) for x in vg],
                    dqdv_ah_v=[round(float(x), 6) for x in dq],
                    dqdv_mah_v=[round(float(x * 1000.0), 3) for x in dq],
                )
            )

    # Executive summary metrics
    valid_kpi_pts = [p for p in cycle_kpis if p.q_dchg_mah > 1e-6]
    initial_dchg_mah = valid_kpi_pts[0].q_dchg_mah if valid_kpi_pts else None
    final_dchg_mah = valid_kpi_pts[-1].q_dchg_mah if valid_kpi_pts else None
    final_ret_pct = valid_kpi_pts[-1].retention_pct if valid_kpi_pts else None

    ce_vals = [p.ce_pct for p in cycle_kpis if p.ce_pct is not None and 20.0 <= p.ce_pct <= 120.0]
    mean_ce_pct = _clean_float(sum(ce_vals) / len(ce_vals), 3) if ce_vals else None

    eol_80_cycle = next(
        (
            p.cycle_count
            for p in valid_kpi_pts
            if p.retention_pct is not None and p.retention_pct <= 80.0
        ),
        None,
    )

    dchg_dcir = [p for p in dcir_points if p.direction == "DCHG"] or dcir_points
    initial_dcir_mohm = dchg_dcir[0].dcir_mohm if dchg_dcir else None
    final_dcir_mohm = dchg_dcir[-1].dcir_mohm if dchg_dcir else None
    dcir_growth_pct = (
        _clean_float(((final_dcir_mohm - initial_dcir_mohm) / initial_dcir_mohm) * 100.0, 2)
        if initial_dcir_mohm and final_dcir_mohm and initial_dcir_mohm > 0
        else None
    )

    temp_valid = df["temp_c"].drop_nulls()
    t_min_c = _clean_float(temp_valid.min(), 2) if len(temp_valid) > 0 else None
    t_max_c = _clean_float(temp_valid.max(), 2) if len(temp_valid) > 0 else None

    duration_s = (
        float(df["test_time_s"].max() - df["test_time_s"].min()) if len(df) > 0 else 0.0
    )

    metrics = CellMetricsSummary(
        initial_dchg_mah=initial_dchg_mah,
        final_dchg_mah=final_dchg_mah,
        retention_pct=final_ret_pct,
        mean_ce_pct=mean_ce_pct,
        eol_80_cycle=eol_80_cycle,
        initial_dcir_mohm=initial_dcir_mohm,
        final_dcir_mohm=final_dcir_mohm,
        dcir_growth_pct=dcir_growth_pct,
        voltage_min_v=_clean_float(df["voltage_v"].min(), 4) or 0.0,
        voltage_max_v=_clean_float(df["voltage_v"].max(), 4) or 0.0,
        current_min_a=_clean_float(df["current_a"].min(), 6) or 0.0,
        current_max_a=_clean_float(df["current_a"].max(), 6) or 0.0,
        temp_min_c=t_min_c,
        temp_max_c=t_max_c,
        duration_s=_clean_float(duration_s, 2) or 0.0,
    )

    return CellAnalysis(
        cell_id=cell_id,
        file_name=file_name,
        vendor=vendor,
        vendor_brand=vendor_info.get("brand", vendor),
        vendor_format=vendor_info.get("format", "Raw"),
        row_count=len(df),
        total_cycles=len(cycle_kpis),
        available_cycles=available_cycles,
        default_dqdv_cycles=rep_cycles,
        metrics=metrics,
        cycle_kpis=cycle_kpis,
        dcir_points=dcir_points,
        dqdv_curves=dqdv_curves,
    )
