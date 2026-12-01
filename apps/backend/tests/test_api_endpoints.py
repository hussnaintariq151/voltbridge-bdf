from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from src.main import app
from src.services.demo_service import write_demo_cycler_files

client = TestClient(app)


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert "ARBIN_RES" in body["supported_vendors"]


def test_demo_and_one_click_exports():
    res = client.post("/api/v1/batches/demo")
    assert res.status_code == 200
    batch = res.json()
    batch_id = batch["batch_id"]
    assert batch["total_files"] == 4
    assert len(batch["cells"]) == 4

    # Custom dQ/dV slice
    dqdv_res = client.post(
        f"/api/v1/batches/{batch_id}/dqdv",
        json={"cell_id": "cell_01", "cycles": [1, 20, 40], "direction": "CHG", "v_step": 0.005},
    )
    assert dqdv_res.status_code == 200
    assert len(dqdv_res.json()) == 3

    # One-click exports: Parquet, CSV, JSON
    for fmt, magic in [("parquet", b"PAR1"), ("csv", b"Cell ID"), ("json", b'"batch_id"')]:
        exp_res = client.get(f"/api/v1/batches/{batch_id}/export/{fmt}")
        assert exp_res.status_code == 200
        assert magic in exp_res.content[:64]


def test_mixed_multipart_upload_with_spoof_skip(tmp_path: Path):
    demo_files = write_demo_cycler_files(tmp_path)
    spoof = tmp_path / "spoofed.mpr"
    spoof.write_text("Time,Voltage,Current\n0,3.7,0.5\n", encoding="utf-8")

    upload_payload = []
    handles = []
    try:
        for fp, name, _ in demo_files[:2]:
            fh = open(fp, "rb")
            handles.append(fh)
            upload_payload.append(("files", (name, fh, "application/octet-stream")))
        spoof_fh = open(spoof, "rb")
        handles.append(spoof_fh)
        upload_payload.append(("files", ("spoofed.mpr", spoof_fh, "application/octet-stream")))

        res = client.post("/api/v1/batches/ingest", files=upload_payload)
        assert res.status_code == 200
        data = res.json()
        assert data["total_files"] == 2
        assert len(data["rejected_files"]) == 1
        assert data["rejected_files"][0]["file_name"] == "spoofed.mpr"
    finally:
        for h in handles:
            h.close()
