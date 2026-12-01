from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]
MONOREPO_ROOT = BACKEND_ROOT.parents[1]


def _load_shared_bdf_spec() -> dict[str, Any]:
    """Loads shared constants from packages/constants/bdf_spec.json across monorepo or Docker."""
    candidates = [
        MONOREPO_ROOT / "packages" / "constants" / "bdf_spec.json",
        BACKEND_ROOT / "bdf_spec.json",
    ]
    for path in candidates:
        if path.is_file():
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)

    return {
        "schemaVersion": "1.0.0",
        "bdfColumnMap": {
            "test_time_s": "Test Time / s",
            "voltage_v": "Voltage / V",
            "current_a": "Current / A",
            "cycle_count": "Cycle Count",
            "step_count": "Step Count",
            "temp_c": "Ambient Temperature / degC",
        },
        "vendors": {
            "NEWARE_NDA": {"brand": "Neware", "format": ".nda (Binary)"},
            "NEWARE_NDAX": {"brand": "Neware", "format": ".ndax (ZIP/NDC)"},
            "BIOLOGIC_MPR": {"brand": "BioLogic", "format": ".mpr (EC-Lab Binary)"},
            "BIOLOGIC_MPT": {"brand": "BioLogic", "format": ".mpt (EC-Lab ASCII)"},
            "ARBIN_RES": {"brand": "Arbin", "format": ".res (Jet/ACE DB)"},
            "MACCOR_TXT": {"brand": "Maccor", "format": ".txt (TSV/CSV)"},
            "BDF_PARQUET": {"brand": "BDF Canonical", "format": ".parquet"},
            "BDF_CSV": {"brand": "BDF Canonical", "format": ".csv"},
        },
    }


SHARED_SPEC = _load_shared_bdf_spec()
BDF_SCHEMA_VERSION: str = SHARED_SPEC.get("schemaVersion", "1.0.0")
BDF_COLUMN_MAP: dict[str, str] = SHARED_SPEC["bdfColumnMap"]
VENDOR_METADATA: dict[str, dict[str, Any]] = SHARED_SPEC.get("vendors", {})


class Settings(BaseSettings):
    APP_NAME: str = "VoltBridge BDF Cycler API"
    APP_ENV: str = "development"
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    MAX_FILES_PER_BATCH: int = 12
    MAX_FILE_SIZE_MB: int = 250
    DEFAULT_PULSE_WINDOW_S: float = 10.0
    DEFAULT_DQDV_V_STEP: float = 0.005
    TMP_BATCH_DIR: Path = Path(tempfile.gettempdir()) / "voltbridge_batches"

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> list[str]:
        if self.CORS_ORIGINS.strip() == "*":
            return ["*"]
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
os.makedirs(settings.TMP_BATCH_DIR, exist_ok=True)
