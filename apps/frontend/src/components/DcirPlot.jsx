import { useMemo, useState } from "react";
import { Activity, Loader2 } from "lucide-react";
import { PULSE_WINDOW_OPTIONS } from "@bdf/constants";
import PlotlyChart from "./PlotlyChart";

export default function DcirPlot({
  cells,
  cellColorMap,
  pulseWindowS,
  isUpdatingPulse,
  onPulseWindowChange,
  plotTheme,
}) {
  const [unitMode, setUnitMode] = useState("growth"); // "growth" | "mohm" | "ohm"
  const [direction, setDirection] = useState("DCHG"); // "DCHG" | "CHG"

  const { traces, layout, hasAnyPoints } = useMemo(() => {
    let totalPts = 0;

    const plotTraces = cells.map((cell) => {
      const pts = (cell.dcir_points || []).filter((p) => p.direction === direction);
      totalPts += pts.length;

      const x = pts.map((p) => p.cycle_count);
      const y = pts.map((p) => {
        if (unitMode === "growth") return p.dcir_growth_pct;
        if (unitMode === "ohm") return p.dcir_ohm;
        return p.dcir_mohm;
      });

      const unitSuffix = unitMode === "growth" ? "%" : unitMode === "ohm" ? " Ω" : " mΩ";
      const color = cellColorMap[cell.cell_id] || "#059669";

      return {
        x,
        y,
        type: "scatter",
        mode: "lines+markers",
        name: cell.file_name,
        line: { color, width: 2.2 },
        marker: { color, size: 5.2, opacity: 0.92 },
        hovertemplate: `<b>${cell.file_name}</b><br>Cycle %{x} (${direction}): <b>%{y:.2f}${unitSuffix}</b><extra></extra>`,
      };
    });

    const yTitle =
      unitMode === "growth"
        ? "Relative DCIR (Baseline = 100%)"
        : unitMode === "ohm"
        ? "DCIR (Ω)"
        : "DCIR (mΩ)";

    return {
      hasAnyPoints: totalPts > 0,
      traces: plotTraces,
      layout: {
        autosize: true,
        paper_bgcolor: plotTheme.paperBg,
        plot_bgcolor: plotTheme.plotBg,
        font: { family: "Inter, system-ui, sans-serif", color: plotTheme.fontColor },
        margin: { l: 58, r: 18, t: 24, b: 44 },
        hovermode: "x unified",
        hoverlabel: {
          bgcolor: plotTheme.hoverBg,
          bordercolor: plotTheme.hoverBorder,
          font: { family: "JetBrains Mono, monospace", size: 11, color: plotTheme.hoverText },
        },
        xaxis: {
          title: { text: "Cycle Number", font: { size: 11.5, color: plotTheme.axisTitleColor } },
          gridcolor: plotTheme.gridColor,
          linecolor: plotTheme.lineColor,
          mirror: true,
          ticks: "outside",
          tickcolor: plotTheme.lineColor,
          zerolinecolor: plotTheme.zeroLineColor,
          tickfont: { family: "JetBrains Mono, monospace", size: 10.5, color: plotTheme.tickColor },
        },
        yaxis: {
          title: { text: yTitle, font: { size: 11.5, color: plotTheme.axisTitleColor } },
          gridcolor: plotTheme.gridColor,
          linecolor: plotTheme.lineColor,
          mirror: true,
          ticks: "outside",
          tickcolor: plotTheme.lineColor,
          zerolinecolor: plotTheme.zeroLineColor,
          tickfont: { family: "JetBrains Mono, monospace", size: 10.5, color: plotTheme.tickColor },
        },
        legend: {
          orientation: "h",
          yanchor: "bottom",
          y: 1.03,
          xanchor: "left",
          x: 0,
          font: { size: 10.5, color: plotTheme.fontColor },
        },
      },
    };
  }, [cells, cellColorMap, unitMode, direction, plotTheme]);

  return (
    <div className="vq-panel vq-plot-card">
      <div className="vq-plot-header wrap">
        <div className="vq-plot-heading">
          <span className="vq-plot-icon amber">
            <Activity size={15} />
          </span>
          <div>
            <h3>DCIR Growth (REST → {direction})</h3>
            <span className="vq-plot-sub">Pulse ΔV/ΔI resistance tracking</span>
          </div>
        </div>

        <div className="vq-plot-controls">
          <label className="vq-select-pill" title="Pulse window duration">
            {isUpdatingPulse && <Loader2 size={12} className="spin" />}
            <span>Δt:</span>
            <select
              value={pulseWindowS}
              disabled={isUpdatingPulse}
              onChange={(e) => onPulseWindowChange(Number(e.target.value))}
            >
              {PULSE_WINDOW_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </label>

          <div className="vq-segmented">
            <button
              type="button"
              className={direction === "DCHG" ? "active" : ""}
              onClick={() => setDirection("DCHG")}
            >
              DCHG
            </button>
            <button
              type="button"
              className={direction === "CHG" ? "active" : ""}
              onClick={() => setDirection("CHG")}
            >
              CHG
            </button>
          </div>

          <div className="vq-segmented">
            <button
              type="button"
              className={unitMode === "growth" ? "active" : ""}
              onClick={() => setUnitMode("growth")}
            >
              Growth %
            </button>
            <button
              type="button"
              className={unitMode === "mohm" ? "active" : ""}
              onClick={() => setUnitMode("mohm")}
            >
              mΩ
            </button>
            <button
              type="button"
              className={unitMode === "ohm" ? "active" : ""}
              onClick={() => setUnitMode("ohm")}
            >
              Ω
            </button>
          </div>
        </div>
      </div>

      <div className="vq-plot-canvas">
        {hasAnyPoints ? (
          <PlotlyChart data={traces} layout={layout} />
        ) : (
          <div className="vq-empty-plot">
            No REST → {direction} step transitions detected. Switch direction to{" "}
            {direction === "DCHG" ? "CHG" : "DCHG"}.
          </div>
        )}
      </div>
    </div>
  );
}
