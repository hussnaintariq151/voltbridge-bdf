from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CycleKpiPoint(BaseModel):
    cycle_count: int
    q_chg_ah: float
    q_dchg_ah: float
    q_chg_mah: float
    q_dchg_mah: float
    e_chg_wh: float
    e_dchg_wh: float
    ce_pct: float | None = None
    ee_pct: float | None = None
    v_mean_dchg_v: float | None = None
    retention_pct: float | None = None
    temp_max_c: float | None = None


class DcirCyclePoint(BaseModel):
    cycle_count: int
    direction: Literal["CHG", "DCHG"]
    dcir_ohm: float
    dcir_mohm: float
    dcir_growth_pct: float | None = None
    dt_pulse_s: float


class DqdvCurve(BaseModel):
    cell_id: str
    file_name: str
    cycle_count: int
    direction: Literal["CHG", "DCHG"]
    voltage_v: list[float]
    dqdv_ah_v: list[float]
    dqdv_mah_v: list[float]


class DqdvRequest(BaseModel):
    cell_id: str
    cycles: list[int] = Field(min_length=1, max_length=12)
    direction: Literal["CHG", "DCHG"] = "DCHG"
    v_step: float = Field(default=0.005, ge=0.001, le=0.05)


class CellMetricsSummary(BaseModel):
    initial_dchg_mah: float | None = None
    final_dchg_mah: float | None = None
    retention_pct: float | None = None
    mean_ce_pct: float | None = None
    eol_80_cycle: int | None = None
    initial_dcir_mohm: float | None = None
    final_dcir_mohm: float | None = None
    dcir_growth_pct: float | None = None
    voltage_min_v: float
    voltage_max_v: float
    current_min_a: float
    current_max_a: float
    temp_min_c: float | None = None
    temp_max_c: float | None = None
    duration_s: float


class CellAnalysis(BaseModel):
    cell_id: str
    file_name: str
    vendor: str
    vendor_brand: str
    vendor_format: str
    row_count: int
    total_cycles: int
    available_cycles: list[int]
    default_dqdv_cycles: list[int]
    metrics: CellMetricsSummary
    cycle_kpis: list[CycleKpiPoint]
    dcir_points: list[DcirCyclePoint]
    dqdv_curves: list[DqdvCurve]


class RejectedFile(BaseModel):
    file_name: str
    detected_vendor: str
    reason: str


class BatchAnalysisResponse(BaseModel):
    batch_id: str
    created_at: str
    processing_ms: float
    bdf_schema_version: str
    pulse_window_s: float
    dqdv_v_step: float
    total_files: int
    total_rows: int
    cells: list[CellAnalysis]
    rejected_files: list[RejectedFile] = Field(default_factory=list)
