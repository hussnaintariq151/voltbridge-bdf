from __future__ import annotations

import os
import re
from pathlib import Path

import numpy as np
import polars as pl

from .canonical import build_canonical_df, unit_scale


def _parse_biologic_mpt(file_path: str) -> pl.DataFrame:
    """Locale-safe Polars parser for BioLogic ASCII (.mpt) files."""
    with open(file_path, "rb") as f:
        raw_head = [f.readline().decode("latin-1", errors="ignore") for _ in range(5)]

    nb_header = 1
    for line in raw_head:
        m = re.search(r"Nb header lines\s*:\s*(\d+)", line, re.IGNORECASE)
        if m:
            nb_header = int(m.group(1))
            break

    with open(file_path, "r", encoding="latin-1", errors="ignore") as f:
        for _ in range(nb_header - 1):
            f.readline()
        _header_line = f.readline().rstrip("\r\n")
        first_data = f.readline().rstrip("\r\n")

    is_comma_decimal = bool(re.search(r"\d,\d", first_data))

    df_raw = pl.read_csv(
        file_path,
        separator="\t",
        skip_rows=nb_header - 1,
        decimal_comma=is_comma_decimal,
        encoding="latin-1",
        infer_schema_length=5000,
        truncate_ragged_lines=True,
        ignore_errors=True,
    )

    cols = df_raw.columns

    def find_col(patterns: list[str]) -> str | None:
        for pat in patterns:
            for c in cols:
                if re.match(pat, c.strip(), re.IGNORECASE):
                    return c
        return None

    t_col = find_col([r"^time/s$", r"^time\b"])
    v_col = find_col([r"^ewe/v$", r"^ecell/v$", r"^<ewe>/v$", r"^ewe/", r"^ecell/"])
    i_col = find_col(
        [
            r"^i/ma$",
            r"^i/a$",
            r"^<i\>/ma$",
            r"^<i\>/a$",
            r"^control/ma$",
            r"^control/v/ma$",
            r"^i/",
            r"^<i\>/",
            r"^control/",
        ]
    )
    cyc_col = find_col([r"^cycle number$", r"^half cycle$"])
    step_col = find_col([r"^ns$", r"^half cycle$"])
    temp_col = find_col([r"^temperature/°c$", r"^temp", r"^t/°c$"])

    if not t_col or not v_col or not i_col:
        raise ValueError(
            f"Missing core columns in {os.path.basename(file_path)}: t={t_col}, v={v_col}, i={i_col}"
        )

    test_time_s = df_raw[t_col].cast(pl.Float64, strict=False).to_numpy()
    if len(test_time_s) > 0 and not np.isnan(test_time_s[0]):
        test_time_s = test_time_s - test_time_s[0]

    v_unit = v_col.split("/")[-1] if "/" in v_col else "V"
    i_unit = i_col.split("/")[-1] if "/" in i_col else "mA"

    voltage_v = df_raw[v_col].cast(pl.Float64, strict=False).to_numpy() * unit_scale(v_unit, "V")
    current_a = df_raw[i_col].cast(pl.Float64, strict=False).to_numpy() * unit_scale(i_unit, "A")

    if cyc_col:
        cyc_arr = df_raw[cyc_col].cast(pl.Float64, strict=False).fill_null(0).to_numpy()
        cycle_count = (
            (cyc_arr // 2).astype(np.int32)
            if "half" in cyc_col.lower()
            else cyc_arr.astype(np.int32)
        )
    else:
        cycle_count = np.zeros(len(df_raw), dtype=np.int32)

    if step_col:
        step_count = (
            df_raw[step_col].cast(pl.Float64, strict=False).fill_null(0).to_numpy().astype(np.int32)
        )
    else:
        step_count = np.zeros(len(df_raw), dtype=np.int32)

    if temp_col:
        temp_c = df_raw[temp_col].cast(pl.Float64, strict=False).to_numpy()
        temp_c = np.where((temp_c >= -40.0) & (temp_c <= 120.0), temp_c, np.nan)
    else:
        temp_c = np.full(len(df_raw), np.nan, dtype=np.float64)

    return build_canonical_df(test_time_s, voltage_v, current_a, cycle_count, step_count, temp_c)


def _parse_biologic_mpr(file_path: str) -> pl.DataFrame:
    """yadg binary parser for BioLogic (.mpr) files."""
    from yadg.extractors import extract

    dt = extract(filetype="eclab.mpr", path=Path(file_path))
    ds = dt if len(dt.data_vars) > 0 else next(iter(dt.children.values()))
    vars_clean = [v for v in ds.data_vars if not v.endswith("_std_err")]

    v_col = next((v for v in ("Ewe", "Ecell", "<Ewe>") if v in vars_clean), None)
    i_col = next((v for v in ("I", "<I>", "control_I") if v in vars_clean), None)
    t_col = "time" if "time" in vars_clean else None

    if not t_col or not v_col or not i_col:
        raise ValueError(
            f"Missing core vars in {os.path.basename(file_path)}: t={t_col}, v={v_col}, i={i_col}"
        )

    test_time_s = np.asarray(ds[t_col].values, dtype=np.float64)
    if len(test_time_s) > 0:
        test_time_s = test_time_s - test_time_s[0]

    v_scale = unit_scale(ds[v_col].attrs.get("units", "V"), "V")
    i_scale = unit_scale(ds[i_col].attrs.get("units", "mA"), "A")

    voltage_v = np.asarray(ds[v_col].values, dtype=np.float64) * v_scale
    current_a = np.asarray(ds[i_col].values, dtype=np.float64) * i_scale

    if "cycle number" in vars_clean:
        cycle_count = np.asarray(ds["cycle number"].values, dtype=np.float64).astype(np.int32)
    elif "half cycle" in vars_clean:
        cycle_count = (np.asarray(ds["half cycle"].values, dtype=np.float64) // 2).astype(np.int32)
    else:
        cycle_count = np.zeros(len(test_time_s), dtype=np.int32)

    if "Ns" in vars_clean:
        step_count = np.asarray(ds["Ns"].values, dtype=np.float64).astype(np.int32)
    elif "half cycle" in vars_clean:
        step_count = np.asarray(ds["half cycle"].values, dtype=np.float64).astype(np.int32)
    else:
        step_count = np.zeros(len(test_time_s), dtype=np.int32)

    temp_col = next((v for v in vars_clean if "temp" in v.lower()), None)
    if temp_col:
        temp_c = np.asarray(ds[temp_col].values, dtype=np.float64)
        temp_c = np.where((temp_c >= -40.0) & (temp_c <= 120.0), temp_c, np.nan)
    else:
        temp_c = np.full(len(test_time_s), np.nan, dtype=np.float64)

    return build_canonical_df(test_time_s, voltage_v, current_a, cycle_count, step_count, temp_c)


def parse_biologic(file_path: str, vendor: str = "BIOLOGIC_MPR") -> pl.DataFrame:
    """Cycler 2 Adapter (Locked v1): BioLogic (.mpr / .mpt) -> BDF-Aligned Canonical Schema."""
    if vendor == "BIOLOGIC_MPT" or file_path.lower().endswith(".mpt"):
        return _parse_biologic_mpt(file_path)
    return _parse_biologic_mpr(file_path)
