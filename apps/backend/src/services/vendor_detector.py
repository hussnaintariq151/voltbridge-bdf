from __future__ import annotations

import os
import zipfile

import polars as pl


def detect_vendor(file_path: str) -> str:
    """
    Locked v1: Deterministic magic-byte & structural detector for core battery cyclers
    (Neware, BioLogic, Arbin, Maccor) plus canonical BDF Parquet/CSV round-trip files.
    Spoofed extensions (e.g. CSV renamed to .mpr or random ZIP renamed to .ndax) return UNKNOWN.
    """
    if not os.path.isfile(file_path) or os.path.getsize(file_path) < 16:
        return "UNKNOWN"

    with open(file_path, "rb") as f:
        head = f.read(64)

    # --- BRAND 1: BioLogic ---
    if head.startswith(b"BIO-LOGIC MODULAR FILE"):
        return "BIOLOGIC_MPR"

    head_nobom = head.lstrip(b"\xef\xbb\xbf")
    if head_nobom.startswith((b"EC-Lab ASCII FILE", b"BT-Lab ASCII FILE")):
        return "BIOLOGIC_MPT"

    # --- BRAND 2: Neware ---
    if head.startswith(b"NEWARE"):
        return "NEWARE_NDA"

    if head.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(file_path, "r") as zf:
                basenames = {os.path.basename(n).lower() for n in zf.namelist()}
                if any(b.endswith(".ndc") for b in basenames) or (
                    basenames & {"testinfo.xml", "versioninfo.xml", "step.xml"}
                ):
                    return "NEWARE_NDAX"
        except zipfile.BadZipFile:
            return "CORRUPT_ZIP"
        return "UNKNOWN"

    # --- BRAND 3: Arbin ---
    if b"Standard Jet DB" in head[:32] or b"Standard ACE DB" in head[:32]:
        return "ARBIN_RES"

    # --- CANONICAL ROUND-TRIP: BDF Parquet ---
    if head.startswith(b"PAR1"):
        try:
            schema_cols = {c.strip().lower() for c in pl.read_parquet_schema(file_path).keys()}
            if {"test time / s", "voltage / v", "current / a"}.issubset(schema_cols) or {
                "test_time_s",
                "voltage_v",
                "current_a",
            }.issubset(schema_cols):
                return "BDF_PARQUET"
        except Exception:
            pass
        return "UNKNOWN"

    # --- BRAND 4: Maccor (ASCII / TSV) + Official BDF CSV ---
    if b"\x00" not in head:
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = [f.readline() for _ in range(50)]
            text_lower = "\n".join(lines).lower()

            # Fingerprint A: Standard or double-quoted Maccor metadata
            if (
                "today's date" in text_lower or "today''s date" in text_lower
            ) and "date of test" in text_lower:
                return "MACCOR_TXT"

            # Check official BDF CSV header before Maccor table tokens
            first_nonempty = next((ln.strip() for ln in lines if ln.strip()), "")
            if first_nonempty:
                first_cols = {
                    c.strip().strip('"').lower()
                    for c in first_nonempty.replace("\t", ",").split(",")
                }
                if {"test time / s", "voltage / v", "current / a"}.issubset(first_cols):
                    return "BDF_CSV"

            # Fingerprint B: Maccor table header (covers A / mA / uA and V / mV)
            rec_tokens = {"rec#", "rec"}
            cyc_tokens = {"cyc#", "cycle", "cycle c", "cycle p"}
            volt_tokens = {
                "volts",
                "mvolts",
                "voltage",
                "voltage [v]",
                "voltage [mv]",
                "voltage (v)",
                "voltage (mv)",
            }
            amp_tokens = {
                "amps",
                "mamps",
                "uamps",
                "current",
                "current [a]",
                "current [ma]",
                "current (a)",
                "current (ma)",
            }

            for line in lines:
                cols = {c.strip().lower() for c in line.replace("\t", ",").split(",")}
                if (
                    (cols & rec_tokens)
                    and (cols & cyc_tokens)
                    and (cols & volt_tokens)
                    and (cols & amp_tokens)
                ):
                    return "MACCOR_TXT"
        except Exception:
            pass

    return "UNKNOWN"
