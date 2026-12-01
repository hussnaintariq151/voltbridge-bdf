import { Eye, EyeOff, Download } from "lucide-react";
import { EXPORT_FORMATS, VENDORS } from "@bdf/constants";

function formatCap(mah) {
  if (mah == null) return "—";
  if (mah >= 1000) return `${(mah / 1000).toFixed(2)} Ah`;
  if (mah < 1) return `${(mah * 1000).toFixed(1)} µAh`;
  return `${mah.toFixed(1)} mAh`;
}

function formatDcir(mohm) {
  if (mohm == null) return "—";
  if (mohm >= 1000) return `${(mohm / 1000).toFixed(2)} Ω`;
  return `${mohm.toFixed(1)} mΩ`;
}

export default function CellRosterStrip({
  cells,
  visibleCellIds,
  cellColorMap,
  onToggleCell,
  onExportSingleCell,
}) {
  if (!cells?.length) return null;

  return (
    <div className="cell-roster-grid">
      {cells.map((cell) => {
        const isVisible = visibleCellIds.includes(cell.cell_id);
        const traceColor = cellColorMap[cell.cell_id];
        const vendorMeta = VENDORS[cell.vendor] || {
          brand: cell.vendor_brand,
          badgeColor: "#64748b",
        };
        const m = cell.metrics || {};

        return (
          <div
            key={cell.cell_id}
            onClick={() => onToggleCell(cell.cell_id)}
            className={`cell-card ${isVisible ? "active" : "muted"}`}
            style={{ "--cell-accent": traceColor }}
          >
            <div className="cell-card-header">
              <div className="cell-title-wrap">
                <span className="cell-trace-swatch" style={{ backgroundColor: traceColor }} />
                <span className="cell-filename" title={cell.file_name}>
                  {cell.file_name}
                </span>
              </div>

              <div className="cell-card-tools" onClick={(e) => e.stopPropagation()}>
                <button
                  type="button"
                  className="icon-tool-btn"
                  title="Download single-cell strict Official BDF Parquet"
                  onClick={() => onExportSingleCell(EXPORT_FORMATS.PARQUET, cell.cell_id)}
                >
                  <Download size={13} />
                </button>
                <button
                  type="button"
                  className="icon-tool-btn"
                  title={isVisible ? "Hide trace" : "Show trace"}
                  onClick={() => onToggleCell(cell.cell_id)}
                >
                  {isVisible ? <Eye size={13} /> : <EyeOff size={13} />}
                </button>
              </div>
            </div>

            <div className="cell-meta-badges">
              <span
                className="vendor-chip"
                style={{
                  borderColor: `${vendorMeta.badgeColor}55`,
                  color: vendorMeta.badgeColor,
                }}
              >
                {vendorMeta.brand} · {cell.vendor.replace("_", " ")}
              </span>
              <span className="cycles-chip mono">{cell.total_cycles} cyc</span>
              <span className="rows-chip mono">{cell.row_count.toLocaleString()} pts</span>
            </div>

            <div className="cell-kpi-mini-grid">
              <div className="kpi-mini">
                <span className="kpi-mini-label">Initial Q₀</span>
                <span className="kpi-mini-val mono">{formatCap(m.initial_dchg_mah)}</span>
              </div>
              <div className="kpi-mini">
                <span className="kpi-mini-label">Retention</span>
                <span
                  className={`kpi-mini-val mono ${
                    m.retention_pct != null && m.retention_pct < 80 ? "warn-text" : "good-text"
                  }`}
                >
                  {m.retention_pct != null ? `${m.retention_pct.toFixed(1)}%` : "—"}
                </span>
              </div>
              <div className="kpi-mini">
                <span className="kpi-mini-label">DCIR (End)</span>
                <span className="kpi-mini-val mono">{formatDcir(m.final_dcir_mohm)}</span>
              </div>
              <div className="kpi-mini">
                <span className="kpi-mini-label">DCIR Δ</span>
                <span
                  className={`kpi-mini-val mono ${
                    m.dcir_growth_pct != null && m.dcir_growth_pct > 35 ? "warn-text" : ""
                  }`}
                >
                  {m.dcir_growth_pct != null
                    ? `${m.dcir_growth_pct >= 0 ? "+" : ""}${m.dcir_growth_pct.toFixed(1)}%`
                    : "—"}
                </span>
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
