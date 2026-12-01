import {
  Database,
  Download,
  FileJson,
  FileSpreadsheet,
  Loader2,
  CheckCircle2,
  Clock,
} from "lucide-react";
import { EXPORT_FORMATS } from "@bdf/constants";

export default function ExportBar({ batch, exportingFormat, onExport }) {
  if (!batch) return null;

  const isBusy = (fmt) => exportingFormat === fmt;

  return (
    <div className="vq-ribbon-bar">
      <div className="vq-ribbon-telemetry">
        <span className="vq-harmonized-badge">
          <CheckCircle2 size={13} />
          <span>BDF v{batch.bdf_schema_version} Verified</span>
        </span>

        <div className="vq-kpi-stat">
          <span className="vq-kpi-label">Cohort</span>
          <strong className="mono">{batch.total_files} Cells</strong>
        </div>

        <div className="vq-kpi-divider" />

        <div className="vq-kpi-stat">
          <span className="vq-kpi-label">Time-Series Points</span>
          <strong className="mono">{batch.total_rows.toLocaleString()}</strong>
        </div>

        <div className="vq-kpi-divider" />

        <div className="vq-kpi-stat">
          <span className="vq-kpi-label">Engine Latency</span>
          <strong className="mono text-teal">
            <Clock size={12} /> {Math.round(batch.processing_ms)} ms
          </strong>
        </div>
      </div>

      <div className="vq-export-cluster">
        <span className="vq-export-caption">One-Click Export:</span>

        <button
          type="button"
          className="vq-export-btn primary"
          disabled={Boolean(exportingFormat)}
          onClick={() => onExport(EXPORT_FORMATS.PARQUET)}
          title="Download Zstd-compressed Official BDF Parquet"
        >
          {isBusy(EXPORT_FORMATS.PARQUET) ? (
            <Loader2 size={14} className="spin" />
          ) : (
            <Database size={14} />
          )}
          <span>BDF Parquet</span>
          <Download size={12} />
        </button>

        <button
          type="button"
          className="vq-export-btn"
          disabled={Boolean(exportingFormat)}
          onClick={() => onExport(EXPORT_FORMATS.CSV)}
          title="Download Official BDF CSV"
        >
          {isBusy(EXPORT_FORMATS.CSV) ? (
            <Loader2 size={14} className="spin" />
          ) : (
            <FileSpreadsheet size={14} />
          )}
          <span>BDF CSV</span>
          <Download size={12} />
        </button>

        <button
          type="button"
          className="vq-export-btn"
          disabled={Boolean(exportingFormat)}
          onClick={() => onExport(EXPORT_FORMATS.JSON)}
          title="Download Executive & Cycle KPI JSON Summary"
        >
          {isBusy(EXPORT_FORMATS.JSON) ? (
            <Loader2 size={14} className="spin" />
          ) : (
            <FileJson size={14} />
          )}
          <span>JSON Summary</span>
          <Download size={12} />
        </button>
      </div>
    </div>
  );
}
