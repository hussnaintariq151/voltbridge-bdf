import { useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Award,
  AlertTriangle,
  CheckCircle2,
  Crosshair,
  Download,
  Eye,
  EyeOff,
} from "lucide-react";
import { EXPORT_FORMATS, VENDORS } from "@bdf/constants";

function fmtCap(mah) {
  if (mah == null) return "—";
  if (mah >= 1000) return `${(mah / 1000).toFixed(3)} Ah`;
  if (mah < 1) return `${(mah * 1000).toFixed(1)} µAh`;
  return `${mah.toFixed(1)} mAh`;
}

function fmtDcir(mohm) {
  if (mohm == null) return "—";
  if (mohm >= 1000) return `${(mohm / 1000).toFixed(2)} Ω`;
  return `${mohm.toFixed(1)} mΩ`;
}

const COLUMNS = [
  { key: "file_name", label: "Test / Channel", align: "left", sortable: true },
  { key: "vendor", label: "Cycler Hardware", align: "left", sortable: true },
  { key: "status", label: "R&D Diagnostic", align: "left", sortable: false },
  { key: "total_cycles", label: "Cycles", align: "right", sortable: true },
  { key: "initial_dchg_mah", label: "Initial Q₀", align: "right", sortable: true },
  { key: "final_dchg_mah", label: "Final Q", align: "right", sortable: true },
  { key: "retention_pct", label: "Retention %", align: "left", sortable: true },
  { key: "mean_ce_pct", label: "Mean CE %", align: "right", sortable: true },
  { key: "final_dcir_mohm", label: "End DCIR", align: "right", sortable: true },
  { key: "dcir_growth_pct", label: "ΔDCIR %", align: "right", sortable: true },
  { key: "actions", label: "BDF Export", align: "right", sortable: false },
];

export default function CellComparisonTable({
  cells,
  visibleCellIds,
  cellColorMap,
  onToggleCell,
  onSoloCell,
  onShowAllCells,
  onExportSingleCell,
}) {
  const [sortKey, setSortKey] = useState("retention_pct");
  const [sortDir, setSortDir] = useState("desc");
  const [vendorFilter, setVendorFilter] = useState("ALL");

  const handleSort = (key) => {
    if (sortKey === key) {
      setSortDir((prev) => (prev === "asc" ? "desc" : "asc"));
    } else {
      setSortKey(key);
      setSortDir(key === "file_name" || key === "vendor" ? "asc" : "desc");
    }
  };

  // Identify top retention winner when >= 2 valid cells exist
  const bestCellId = useMemo(() => {
    if (!cells || cells.length < 2) return null;
    let best = null;
    let maxRet = -Infinity;
    for (const c of cells) {
      const r = c.metrics?.retention_pct;
      if (r != null && r > maxRet) {
        maxRet = r;
        best = c.cell_id;
      }
    }
    return best;
  }, [cells]);

  const uniqueBrands = useMemo(() => {
    const brands = new Set((cells || []).map((c) => c.vendor_brand));
    return ["ALL", ...Array.from(brands)];
  }, [cells]);

  const sortedCells = useMemo(() => {
    const filtered = (cells || []).filter(
      (c) => vendorFilter === "ALL" || c.vendor_brand === vendorFilter
    );

    return [...filtered].sort((a, b) => {
      const getVal = (item) => {
        if (sortKey === "file_name") return item.file_name.toLowerCase();
        if (sortKey === "vendor") return item.vendor_brand.toLowerCase();
        if (sortKey === "total_cycles") return item.total_cycles ?? -Infinity;
        return item.metrics?.[sortKey] ?? -Infinity;
      };

      const va = getVal(a);
      const vb = getVal(b);
      if (va < vb) return sortDir === "asc" ? -1 : 1;
      if (va > vb) return sortDir === "asc" ? 1 : -1;
      return 0;
    });
  }, [cells, vendorFilter, sortKey, sortDir]);

  if (!cells?.length) return null;

  const allVisible = visibleCellIds.length === cells.length;

  return (
    <section className="vq-panel vq-table-panel">
      <div className="vq-panel-header">
        <div className="vq-panel-title-group">
          <h2 className="vq-section-title">Harmonized Cell Cohort &amp; KPI Summary</h2>
          <span className="vq-count-pill mono">
            {visibleCellIds.length}/{cells.length} Plotted
          </span>
        </div>

        <div className="vq-table-toolbar">
          <div className="vq-filter-pills">
            {uniqueBrands.map((brand) => (
              <button
                key={brand}
                type="button"
                className={`vq-filter-chip ${vendorFilter === brand ? "active" : ""}`}
                onClick={() => setVendorFilter(brand)}
              >
                {brand === "ALL" ? "All Cyclers" : brand}
              </button>
            ))}
          </div>

          {!allVisible && (
            <button type="button" className="vq-btn-subtle" onClick={onShowAllCells}>
              Show All Traces
            </button>
          )}
        </div>
      </div>

      <div className="vq-table-scroll">
        <table className="vq-table">
          <thead>
            <tr>
              <th className="vq-th-vis">Plot</th>
              {COLUMNS.map((col) => (
                <th
                  key={col.key}
                  className={`align-${col.align} ${col.sortable ? "sortable" : ""}`}
                  onClick={() => col.sortable && handleSort(col.key)}
                >
                  <span className="th-inner">
                    <span>{col.label}</span>
                    {col.sortable && (
                      <span className="sort-icon">
                        {sortKey === col.key ? (
                          sortDir === "asc" ? (
                            <ArrowUp size={12} />
                          ) : (
                            <ArrowDown size={12} />
                          )
                        ) : (
                          <ArrowUpDown size={11} className="muted-sort" />
                        )}
                      </span>
                    )}
                  </span>
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {sortedCells.map((cell) => {
              const isVisible = visibleCellIds.includes(cell.cell_id);
              const isSolo = visibleCellIds.length === 1 && visibleCellIds[0] === cell.cell_id;
              const color = cellColorMap[cell.cell_id] || "#0284c7";
              const m = cell.metrics || {};
              const vendorMeta = VENDORS[cell.vendor] || {
                brand: cell.vendor_brand,
                badgeColor: "#64748b",
              };

              const isWinner = cell.cell_id === bestCellId;
              const hasKneeOrWarning =
                m.eol_80_cycle != null ||
                (m.retention_pct != null && m.retention_pct < 85) ||
                (m.dcir_growth_pct != null && m.dcir_growth_pct > 45);

              const retClamped =
                m.retention_pct != null ? Math.max(0, Math.min(105, m.retention_pct)) : 0;

              return (
                <tr key={cell.cell_id} className={isVisible ? "row-active" : "row-muted"}>
                  {/* Trace Visibility + Color Swatch */}
                  <td className="vq-td-vis">
                    <button
                      type="button"
                      className="vis-toggle-btn"
                      onClick={() => onToggleCell(cell.cell_id)}
                      title={isVisible ? "Hide trace from plots" : "Show trace on plots"}
                    >
                      <span
                        className="trace-indicator-dot"
                        style={{
                          backgroundColor: isVisible ? color : "transparent",
                          borderColor: color,
                        }}
                      />
                      {isVisible ? <Eye size={13} /> : <EyeOff size={13} />}
                    </button>
                  </td>

                  {/* Channel Name + Solo Trigger */}
                  <td className="align-left">
                    <div className="channel-cell-wrap">
                      <span className="channel-name" title={cell.file_name}>
                        {cell.file_name}
                      </span>
                      <button
                        type="button"
                        className={`solo-chip ${isSolo ? "active" : ""}`}
                        onClick={() => onSoloCell(cell.cell_id)}
                        title={isSolo ? "Restore all traces" : "Isolate only this cell on plots"}
                      >
                        <Crosshair size={11} />
                        <span>{isSolo ? "Soloed" : "Solo"}</span>
                      </button>
                    </div>
                  </td>

                  {/* Vendor Hardware Badge */}
                  <td className="align-left">
                    <span className="vq-vendor-badge">
                      <span
                        className="vq-vendor-dot"
                        style={{ backgroundColor: vendorMeta.badgeColor }}
                      />
                      <strong>{vendorMeta.brand}</strong>
                      <span className="vq-vendor-fmt">{cell.vendor.split("_")[1] || "RAW"}</span>
                    </span>
                  </td>

                  {/* R&D Diagnostic Status */}
                  <td className="align-left">
                    {isWinner ? (
                      <span className="vq-status-pill winner">
                        <Award size={12} />
                        <span>Top Retention</span>
                      </span>
                    ) : hasKneeOrWarning ? (
                      <span className="vq-status-pill warning">
                        <AlertTriangle size={12} />
                        <span>
                          {m.eol_80_cycle ? `EoL80 @ Cyc ${m.eol_80_cycle}` : "Accelerated Fade"}
                        </span>
                      </span>
                    ) : (
                      <span className="vq-status-pill stable">
                        <CheckCircle2 size={12} />
                        <span>Nominal Aging</span>
                      </span>
                    )}
                  </td>

                  {/* Cycles */}
                  <td className="align-right mono">{cell.total_cycles}</td>

                  {/* Initial Capacity */}
                  <td className="align-right mono">{fmtCap(m.initial_dchg_mah)}</td>

                  {/* Final Capacity */}
                  <td className="align-right mono">{fmtCap(m.final_dchg_mah)}</td>

                  {/* Retention % with inline bar */}
                  <td className="align-left">
                    {m.retention_pct != null ? (
                      <div className="ret-progress-cell">
                        <span
                          className={`mono ret-val ${
                            m.retention_pct < 80 ? "text-danger" : "text-strong"
                          }`}
                        >
                          {m.retention_pct.toFixed(1)}%
                        </span>
                        <div className="ret-bar-track">
                          <div
                            className="ret-bar-fill"
                            style={{
                              width: `${(retClamped / 105) * 100}%`,
                              backgroundColor: m.retention_pct < 80 ? "#e11d48" : color,
                            }}
                          />
                        </div>
                      </div>
                    ) : (
                      <span className="mono">—</span>
                    )}
                  </td>

                  {/* Mean CE % */}
                  <td className="align-right mono">
                    {m.mean_ce_pct != null ? `${m.mean_ce_pct.toFixed(2)}%` : "—"}
                  </td>

                  {/* Final DCIR */}
                  <td className="align-right mono">{fmtDcir(m.final_dcir_mohm)}</td>

                  {/* DCIR Growth % */}
                  <td
                    className={`align-right mono ${
                      m.dcir_growth_pct != null && m.dcir_growth_pct > 40 ? "text-danger" : ""
                    }`}
                  >
                    {m.dcir_growth_pct != null
                      ? `${m.dcir_growth_pct >= 0 ? "+" : ""}${m.dcir_growth_pct.toFixed(1)}%`
                      : "—"}
                  </td>

                  {/* Per-Cell BDF Export */}
                  <td className="align-right">
                    <div className="row-export-btns">
                      <button
                        type="button"
                        className="row-dl-btn"
                        title="Download strict single-cell BDF Parquet"
                        onClick={() => onExportSingleCell(EXPORT_FORMATS.PARQUET, cell.cell_id)}
                      >
                        <Download size={11} />
                        <span>Parquet</span>
                      </button>
                      <button
                        type="button"
                        className="row-dl-btn"
                        title="Download strict single-cell BDF CSV"
                        onClick={() => onExportSingleCell(EXPORT_FORMATS.CSV, cell.cell_id)}
                      >
                        <span>CSV</span>
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
