from __future__ import annotations

import os
import re
import shutil
import tempfile

import numpy as np
import polars as pl

from .canonical import build_canonical_df


def parse_neware(file_path: str, vendor: str = "NEWARE_NDA") -> pl.DataFrame:
    """
    Cycler 1 Adapter (Locked v1): Neware (.nda / .ndax) -> BDF-Aligned Canonical Polars Schema.
    """
    import NewareNDA

    expected_ext = ".ndax" if vendor == "NEWARE_NDAX" else ".nda"
    tmp_copy: str | None = None
    target_path = file_path

    if not file_path.lower().endswith(expected_ext):
        fd, tmp_copy = tempfile.mkstemp(suffix=expected_ext)
        os.close(fd)
        shutil.copyfile(file_path, tmp_copy)
        target_path = tmp_copy

    try:
        pdf = NewareNDA.read(target_path)
    finally:
        if tmp_copy and os.path.exists(tmp_copy):
            os.remove(tmp_copy)

    # 1. Voltage -> Volts (V)
    volt_col = next((c for c in pdf.columns if "volt" in c.lower()), None)
    if volt_col is None:
        raise ValueError(f"Voltage column missing in {os.path.basename(file_path)}")
    v_scale = 1e-3 if "(mv)" in volt_col.lower() else 1.0
    voltage_v = pdf[volt_col].to_numpy(dtype=np.float64) * v_scale

    # 2. Current -> strict SI Amperes (A), Charge +, Discharge -
    curr_col = next((c for c in pdf.columns if "curr" in c.lower()), None)
    if curr_col is None:
        raise ValueError(f"Current column missing in {os.path.basename(file_path)}")
    clow = curr_col.lower()
    if "(ma)" in clow:
        i_scale = 1e-3
    elif "(ua)" in clow or "(µa)" in clow:
        i_scale = 1e-6
    else:
        i_scale = 1.0
    current_a = pdf[curr_col].to_numpy(dtype=np.float64) * i_scale

    # 3. Cycle & Step counts
    cycle_count = (
        pdf["Cycle"].to_numpy(dtype=np.int32)
        if "Cycle" in pdf.columns
        else np.ones(len(pdf), dtype=np.int32)
    )
    step_count = (
        pdf["Step"].to_numpy(dtype=np.int32)
        if "Step" in pdf.columns
        else np.ones(len(pdf), dtype=np.int32)
    )

    # 4. Continuous monotonic test_time_s (stitch step-relative 'Time')
    step_time = pdf["Time"].to_numpy(dtype=np.float64)
    resets = np.zeros(len(step_time), dtype=bool)
    if len(step_time) > 1:
        resets[1:] = (step_count[1:] != step_count[:-1]) | (step_time[1:] < step_time[:-1])

    offsets = np.zeros(len(step_time), dtype=np.float64)
    if resets.any():
        reset_idx = np.flatnonzero(resets)
        step_ends = np.maximum(step_time[reset_idx - 1], 0.0)
        cum_offsets = np.cumsum(step_ends)
        for k, idx in enumerate(reset_idx):
            end = reset_idx[k + 1] if k + 1 < len(reset_idx) else len(step_time)
            offsets[idx:end] = cum_offsets[k]

    test_time_s = step_time + offsets
    if len(test_time_s) > 0:
        test_time_s = test_time_s - test_time_s[0]

    # 5. Temperature (T1 / Temp / Temperature) with physical sensor guard [-40, 120] C
    temp_col = next(
        (c for c in pdf.columns if re.fullmatch(r"t1|temp.*|temperature.*", c.strip().lower())),
        None,
    )
    if temp_col is not None:
        temp_c = pdf[temp_col].to_numpy(dtype=np.float64)
        temp_c = np.where((temp_c >= -40.0) & (temp_c <= 120.0), temp_c, np.nan)
    else:
        temp_c = np.full(len(pdf), np.nan, dtype=np.float64)

    return build_canonical_df(test_time_s, voltage_v, current_a, cycle_count, step_count, temp_c)
