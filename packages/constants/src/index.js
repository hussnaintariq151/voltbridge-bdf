import bdfSpec from "../bdf_spec.json";

export const BDF_SPEC = bdfSpec;
export const BDF_SCHEMA_VERSION = bdfSpec.schemaVersion;
export const BDF_COLUMN_MAP = bdfSpec.bdfColumnMap;
export const VENDORS = bdfSpec.vendors;
export const SUPPORTED_EXTENSIONS = bdfSpec.supportedExtensions;
export const DEFAULTS = bdfSpec.defaults;
export const TRACE_PALETTE = bdfSpec.tracePalette;

export const EXPORT_FORMATS = Object.freeze({
  PARQUET: "parquet",
  CSV: "csv",
  JSON: "json",
});

export const PULSE_WINDOW_OPTIONS = [
  { label: "1s Ohmic", value: 1.0 },
  { label: "5s Short Pulse", value: 5.0 },
  { label: "10s Standard", value: 10.0 },
  { label: "30s Long Pulse", value: 30.0 },
];
