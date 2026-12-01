from __future__ import annotations

import zipfile
from pathlib import Path

import numpy as np

from src.services.adapters import ingest_file, repair_monotonic_time, to_bdf
from src.services.analytics_engine import compute_cycle_kpis, compute_dcir, compute_dqdv
from src.services.demo_service import write_demo_cycler_files
from src.services.vendor_detector import detect_vendor


def test_negative_spoof_detection(tmp_path: Path):
    fake_mpr = tmp_path / "fake.mpr"
    fake_mpr.write_text("Time,Voltage,Current\n0,3.7,0.5\n", encoding="utf-8")
    assert detect_vendor(str(fake_mpr)) == "UNKNOWN"

    generic_csv = tmp_path / "custom.txt"
    generic_csv.write_text("Time,Cycle,Voltage,Current\n0,1,3.7,0.5\n", encoding="utf-8")
    assert detect_vendor(str(generic_csv)) == "UNKNOWN"

    fake_ndax = tmp_path / "fake.ndax"
    with zipfile.ZipFile(fake_ndax, "w") as zf:
        zf.writestr("hello.txt", "not neware")
    assert detect_vendor(str(fake_ndax)) == "UNKNOWN"


def test_monotonic_time_repair():
    raw_t = np.array([0.0, 10.0, 20.0, 12.0, 17.0, 22.0])
    fixed = repair_monotonic_time(raw_t)
    assert np.all(np.diff(fixed) >= 0.0)
    # Interval after checkpoint drop (17 - 12 = 5s) must remain intact
    assert np.isclose(fixed[4] - fixed[3], 5.0)


def test_cross_vendor_ingestion_and_analytics(tmp_path: Path):
    demo_files = write_demo_cycler_files(tmp_path)
    assert len(demo_files) == 4

    for file_path, _label, _override in demo_files:
        vendor, df_canon = ingest_file(str(file_path))
        assert vendor in ("MACCOR_TXT", "BIOLOGIC_MPT", "BDF_PARQUET")
        assert len(df_canon) > 100

        # Monotonic time & physical voltage checks
        dt = df_canon["test_time_s"].diff().drop_nulls()
        assert bool((dt >= 0).all())
        assert df_canon["voltage_v"].min() > 2.0
        assert df_canon["voltage_v"].max() < 4.5

        # KPIs, DCIR, dQ/dV, and BDF export schema
        kpis = compute_cycle_kpis(df_canon)
        assert len(kpis) == 40
        assert kpis["retention_pct"][0] == 100.0

        dcir = compute_dcir(df_canon, pulse_window_s=10.0)
        assert len(dcir) > 0

        vg, dq = compute_dqdv(df_canon, cycle_num=2, step_type="DCHG", v_step=0.005)
        assert len(vg) > 20
        assert len(vg) == len(dq)

        bdf_df = to_bdf(df_canon)
        assert "Test Time / s" in bdf_df.columns
        assert "Voltage / V" in bdf_df.columns
        assert "Current / A" in bdf_df.columns
