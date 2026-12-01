from __future__ import annotations

import os
import re

import numpy as np
import polars as pl

from .canonical import build_canonical_df, repair_monotonic_time


def _parse_maccor_time_to_sec(series: pl.Series) -> np.ndarray:
    """Convert Maccor '0d 00:05:12.5' or plain numeric seconds into Float64 seconds."""
    sample = next(
        (str(x).strip() for x in series.head(20).to_list() if x is not None and str(x).strip()),
        "",
    )
    if "d " in sample or ":" in sample:
        out = np.full(len(series), np.nan, dtype=np.float64)
        for i, val in enumerate(series.to_list()):
            if val is None:
                continue
            s = str(val).strip()
            m = re.match(r"(?:(\d+)d\s+)?(\d+):(\d+):([\d\.]+)", s)
            if m:
                days = float(m.group(1) or 0)
                hrs = float(m.group(2))
                mins = float(m.group(3))
                secs = float(m.group(4))
                out[i] = days * 86400.0 + hrs * 3600.0 + mins * 60.0 + secs
        return out

    return (
        series.cast(pl.Utf8)
        .str.replace(",", ".", literal=True)
        .cast(pl.Float64, strict=False)
        .to_numpy()
    )


def _dedupe_stripped_columns(df_raw: pl.DataFrame) -> pl.DataFrame:
    """Strip whitespace from column names safely even when trailing blank tabs exist."""
    rename_map: dict[str, str] = {}
    seen: set[str] = set()
    for idx, col in enumerate(df_raw.columns):
        base = col.strip() or f"_empty_{idx}"
        candidate = base
        suffix = 1
        while candidate in seen:
            candidate = f"{base}_{suffix}"
            suffix += 1
        seen.add(candidate)
        rename_map[col] = candidate
    return df_raw.rename(rename_map)


def parse_maccor(file_path: str) -> pl.DataFrame:
    """
    Cycler 4 Adapter (Locked v1): Maccor (.txt) -> BDF-Aligned Canonical Polars Schema.
    """
    with open(file_path, "r", encoding="latin-1", errors="replace") as f:
        head_lines = [f.readline().rstrip("\r\n") for _ in range(50)]

    header_idx = None
    for idx, line in enumerate(head_lines):
        low = line.lower()
        if ("rec" in low or "cyc" in low) and ("volt" in low or "curr" in low or "amp" in low):
            header_idx = idx
            break
    if header_idx is None:
        raise ValueError(f"Maccor header not found in {os.path.basename(file_path)}")

    sep = "\t" if "\t" in head_lines[header_idx] else ","

    first_data = ""
    for line in head_lines[header_idx + 1 :]:
        if line.strip():
            first_data = line
            break
    is_comma_decimal = bool(re.search(r"\d,\d", first_data))

    df_raw = pl.read_csv(
        file_path,
        separator=sep,
        skip_rows=header_idx,
        quote_char=None,
        infer_schema=False,
        encoding="latin-1",
        truncate_ragged_lines=True,
        ignore_errors=True,
    )

    df_raw = _dedupe_stripped_columns(df_raw)
    cols = df_raw.columns

    def find_col(patterns: list[str]) -> str | None:
        for pat in patterns:
            for c in cols:
                if re.match(pat, c, re.IGNORECASE):
                    return c
        return None

    t_col = find_col([r"^testtime$", r"^test\s*time"])
    v_col = find_col([r"^volts?$", r"^voltage\b"])
    i_col = find_col([r"^m?amps$", r"^current\b"])
    cyc_col = find_col([r"^cyc#$", r"^cycle\s*c$", r"^cycle\s*p$", r"^cycle"])
    step_col = find_col([r"^step$"])
    state_col = find_col([r"^state$", r"^md$"])
    temp_col = find_col([r"^temp", r"^aux\s*#?1$"])

    if not t_col or not v_col or not i_col:
        raise ValueError(
            f"Missing core cols in {os.path.basename(file_path)}: t={t_col}, v={v_col}, i={i_col}"
        )

    df_raw = df_raw.filter(pl.col(v_col).is_not_null() & (pl.col(v_col).str.strip_chars() != ""))

    def to_f64(col_name: str) -> np.ndarray:
        s = df_raw[col_name].str.strip_chars()
        if is_comma_decimal:
            s = s.str.replace(",", ".", literal=True)
        return s.cast(pl.Float64, strict=False).to_numpy()

    test_time_s = _parse_maccor_time_to_sec(df_raw[t_col])
    valid_mask = ~np.isnan(test_time_s)
    df_raw = df_raw.filter(pl.Series(valid_mask))
    test_time_s = repair_monotonic_time(test_time_s[valid_mask])
    if len(test_time_s) > 0:
        test_time_s = test_time_s - test_time_s[0]

    # Voltage (Volts) + mV trap guard (e.g. 'Volts' column holding 1853 mV alongside mAmps)
    voltage_v = to_f64(v_col)
    v_scale = 1e-3 if "mv" in v_col.lower() else 1.0
    if v_scale == 1.0 and "mamp" in i_col.lower():
        med_v = float(np.nanmedian(np.abs(voltage_v))) if len(voltage_v) > 0 else 0.0
        if 100.0 < med_v < 10000.0:
            v_scale = 1e-3
    voltage_v = voltage_v * v_scale

    # Current (Amperes) + strict Maccor State/Md sign enforcement (C -> +I, D -> -I, R -> 0.0)
    i_scale = 1e-3 if ("mamp" in i_col.lower() or "[ma]" in i_col.lower()) else 1.0
    raw_i = to_f64(i_col) * i_scale

    if state_col:
        st_upper = df_raw[state_col].fill_null("").str.strip_chars().str.to_uppercase()
        abs_i = np.abs(raw_i)
        is_dchg = st_upper.str.starts_with("D").to_numpy()
        is_chg = st_upper.str.starts_with("C").to_numpy()
        is_rest = (
            st_upper.str.starts_with("R")
            | st_upper.str.starts_with("O")
            | st_upper.str.starts_with("P")
        ).to_numpy()
        current_a = np.where(
            is_dchg, -abs_i, np.where(is_rest, 0.0, np.where(is_chg, abs_i, raw_i))
        )
    else:
        current_a = raw_i

    cycle_count = (
        df_raw[cyc_col].cast(pl.Int32, strict=False).fill_null(0).to_numpy()
        if cyc_col
        else np.zeros(len(df_raw), dtype=np.int32)
    )
    step_count = (
        df_raw[step_col].cast(pl.Int32, strict=False).fill_null(0).to_numpy()
        if step_col
        else np.zeros(len(df_raw), dtype=np.int32)
    )

    temp_c = np.full(len(df_raw), np.nan, dtype=np.float64)
    if temp_col:
        raw_t = to_f64(temp_col)
        # Only accept physical temperature values (guards against disconnected -2501 aux channels)
        valid_t = np.where((raw_t >= -40.0) & (raw_t <= 120.0), raw_t, np.nan)
        if not np.all(np.isnan(valid_t)):
            temp_c = valid_t

    return build_canonical_df(test_time_s, voltage_v, current_a, cycle_count, step_count, temp_c)
