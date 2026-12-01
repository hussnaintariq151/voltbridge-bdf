import { useEffect, useMemo, useState } from "react";
import { Activity, Loader2 } from "lucide-react";
import { PULSE_WINDOW_OPTIONS } from "@bdf/constants";
import PlotlyChart from "./PlotlyChart";

function buildIntegerCycleAxis(allCycles, plotTheme) {
  const base = {
    title: { text: "Cycle Number", font: { size: 11.5, color: plotTheme.axisTitleColor } },
    gridcolor: plotTheme.gridColor,
    linecolor: plotTheme.lineColor,
    mirror: true,
    ticks: "outside",
    tickcolor: plotTheme.lineColor,
    zeroline: false,
    tickfont: { family: "JetBrains Mono, monospace", size: 10.5, color: plotTheme.tickColor },
  };

  if (!allCycles.length) return base;

  const minC = Math.min(...allCycles);
  const maxC = Math.max(...allCycles);
  const span = maxC - minC;

  if (span === 0) {
    return {
      ...base,
      tickmode: "linear",
      tick0: minC,
      dtick: 1,
      range: [minC - 0.8, maxC + 0.8],
      tickformat: "d",
    };
  }

  if (span <= 15) {
    return {
      ...base,
      tickmode: "linear",
      tick0: minC,
      dtick: 1,
      tickformat: "d",
    };
  }

  return {
    ...base,
    dtick: Math.max(1, Math.ceil(span / 8)),
    tickformat: "d",
  };
}

export default function DcirPlot({
  cells,
  cellColorMap,
  pulseWindowS,
  isUpdatingPulse,
  onPulseWindowChange,
  plotTheme,
}) {
  const [unitMode, setUnitMode] = useState("growth"); // "growth" | "mohm" | "ohm"
  const [direction, setDirection] = useState("DCHG"); // "DCHG" | "CHG" | "AUTO"

  // Auto-switch DCHG <-> CHG if active cells only contain transitions in the other direction
  useEffect(() => {
    if (!cells?.length) return;
    let dchgTotal = 0;
    let chgTotal = 0;
    let cellsWithOnlyChg = 0;
    let cellsWithOnlyDchg = 0;

    for (const c of cells) {
      const pts = c.dcir_points || [];
      const d = pts.filter((p) => p.direction === "DCHG").length;
      const ch = pts.filter((p) => p.direction === "CHG").length;
      dchgTotal += d;
      chgTotal += ch;
      if (ch > 0 && d === 0) cellsWithOnlyChg += 1;
      if (d > 0 && ch === 0) cellsWithOnlyDchg += 1;
    }

    if (dchgTotal === 0 && chgTotal > 0 && direction === "DCHG") {
      setDirection("CHG");
    } else if (chgTotal === 0 && dchgTotal > 0 && direction === "CHG") {
      setDirection("DCHG");
    } else if (cellsWithOnlyChg > 0 && cellsWithOnlyDchg > 0 && direction !== "AUTO") {
      // Mixed cohort where e.g. BioLogic only has CHG pulses and Maccor/Arbin only has DCHG pulses
      setDirection("AUTO");
    }
  }, [cells]);

  const { traces, layout, hasAnyPoints } = useMemo(() => {
    let totalPts = 0;
    const allX = [];

    const plotTraces = cells.map((cell) => {
      const rawPts = cell.dcir_points || [];
      let pts = [];
      let usedDir = direction;

      if (direction === "AUTO") {
        const dPts = rawPts.filter((p) => p.direction === "DCHG");
        if (dPts.length > 0) {
          pts = dPts;
          usedDir = "DCHG";
        } else {
          pts = rawPts.filter((p) => p.direction === "CHG");
          usedDir = "CHG";
        }
      } else {
        pts = rawPts.filter((p) => p.direction === direction);
      }

      totalPts += pts.length;
      const x = pts.map((p) => p.cycle_count);
      allX.push(...x);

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
        name: direction === "AUTO" ? `${cell.file_name} (${usedDir})` : cell.file_name,
        line: { color, width: 2.2 },
        marker: { color, size: pts.length === 1 ? 8 : 5.2, opacity: 0.92 },
        hovertemplate: `<b>${cell.file_name}</b><br>Cycle %{x} (${usedDir}): <b>%{y:.2f}${unitSuffix}</b><extra></extra>`,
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
        xaxis: buildIntegerCycleAxis(allX, plotTheme),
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

  const headerDirLabel = direction === "AUTO" ? "Auto" : direction;

  return (
    <div className="vq-panel vq-plot-card">
      <div className="vq-plot-header wrap">
        <div className="vq-plot-heading">
          <span className="vq-plot-icon amber">
            <Activity size={15} />
          </span>
          <div>
            <h3>DCIR Growth (REST → {headerDirLabel})</h3>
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
            <button
              type="button"
              className={direction === "AUTO" ? "active" : ""}
              onClick={() => setDirection("AUTO")}
              title="Automatically use DCHG or CHG pulse transitions per cell"
            >
              Auto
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
            No REST → Load current transitions detected in selected trace(s).
          </div>
        )}
      </div>
    </div>
  );
}
