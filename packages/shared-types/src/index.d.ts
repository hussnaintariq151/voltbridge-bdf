export type VendorCode =
  | "NEWARE_NDA"
  | "NEWARE_NDAX"
  | "BIOLOGIC_MPR"
  | "BIOLOGIC_MPT"
  | "ARBIN_RES"
  | "MACCOR_TXT"
  | "BDF_PARQUET"
  | "BDF_CSV";

export type StepDirection = "CHG" | "DCHG" | "REST";

export type ExportFormat = "parquet" | "csv" | "json";

export interface CycleKpiPoint {
  cycle_count: number;
  q_chg_ah: number;
  q_dchg_ah: number;
  q_chg_mah: number;
  q_dchg_mah: number;
  e_chg_wh: number;
  e_dchg_wh: number;
  ce_pct: number | null;
  ee_pct: number | null;
  v_mean_dchg_v: number | null;
  retention_pct: number | null;
  temp_max_c: number | null;
}

export interface DcirCyclePoint {
  cycle_count: number;
  direction: "CHG" | "DCHG";
  dcir_ohm: number;
  dcir_mohm: number;
  dcir_growth_pct: number | null;
  dt_pulse_s: number;
}

export interface DqdvCurve {
  cell_id: string;
  file_name: string;
  cycle_count: number;
  direction: "CHG" | "DCHG";
  voltage_v: number[];
  dqdv_ah_v: number[];
  dqdv_mah_v: number[];
}

export interface CellMetricsSummary {
  initial_dchg_mah: number | null;
  final_dchg_mah: number | null;
  retention_pct: number | null;
  mean_ce_pct: number | null;
  eol_80_cycle: number | null;
  initial_dcir_mohm: number | null;
  final_dcir_mohm: number | null;
  dcir_growth_pct: number | null;
  voltage_min_v: number;
  voltage_max_v: number;
  current_min_a: number;
  current_max_a: number;
  temp_min_c: number | null;
  temp_max_c: number | null;
  duration_s: number;
}

export interface CellAnalysis {
  cell_id: string;
  file_name: string;
  vendor: VendorCode;
  vendor_brand: string;
  vendor_format: string;
  row_count: number;
  total_cycles: number;
  available_cycles: number[];
  default_dqdv_cycles: number[];
  metrics: CellMetricsSummary;
  cycle_kpis: CycleKpiPoint[];
  dcir_points: DcirCyclePoint[];
  dqdv_curves: DqdvCurve[];
}

export interface RejectedFile {
  file_name: string;
  detected_vendor: string;
  reason: string;
}

export interface BatchAnalysisResponse {
  batch_id: string;
  created_at: string;
  processing_ms: number;
  bdf_schema_version: string;
  pulse_window_s: number;
  dqdv_v_step: number;
  total_files: number;
  total_rows: number;
  cells: CellAnalysis[];
  rejected_files: RejectedFile[];
}
