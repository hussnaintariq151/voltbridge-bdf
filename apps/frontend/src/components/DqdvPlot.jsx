import { useEffect, useMemo, useState } from "react";
import { Waves, Loader2 } from "lucide-react";
import PlotlyChart from "./PlotlyChart";

const DASH_STYLES = ["solid", "dash", "dot", "dashdot"];

export default function DqdvPlot({
  cells,
  cellColorMap,
  customDqdvMap,
  isLoadingDqdv,
  onRequestCycles,
  plotTheme,
  isThreeCol = false,
}) {
  const [focusCellId, setFocusCellId] = useState("ALL");
  const [direction, setDirection] = useState("DCHG");
  const [absMagnitude, setAbsMagnitude] = useState(true);
  const [selectedCycles, setSelectedCycles] = useState([]);

  const focusedCell = useMemo(
    () => cells.find((c) => c.cell_id === focusCellId) || null,
    [cells, focusCellId]
  );

  useEffect(() => {
    if (focusCellId !== "ALL" && !cells.some((c) => c.cell_id === focusCellId)) {
      setFocusCellId("ALL");
      return;
    }
    if (focusedCell) {
      const defaults = focusedCell.default_dqdv_cycles?.length
        ? focusedCell.default_dqdv_cycles
        : focusedCell.available_cycles.slice(0, 3);
      setSelectedCycles(defaults);
    }
  }, [focusCellId, focusedCell, cells]);

  useEffect(() => {
    if (focusCellId === "ALL") {
      for (const cell of cells) {
        const rep = cell.default_dqdv_cycles || [];
        const pair = rep.length >= 2 ? [rep[0], rep[rep.length - 1]] : rep;
        if (pair.length) {
          onRequestCycles(cell.cell_id, pair, direction);
        }
      }
    } else if (focusedCell && selectedCycles.length > 0) {
      onRequestCycles(focusedCell.cell_id, selectedCycles, direction);
    }
  }, [focusCellId, focusedCell, selectedCycles, direction, cells, onRequestCycles]);

  const toggleCyclePill = (cyc) => {
    setSelectedCycles((prev) => {
      if (prev.includes(cyc)) {
        return prev.length > 1 ? prev.filter((c) => c !== cyc) : prev;
      }
      return [...prev, cyc].sort((a, b) => a - b).slice(-6);
    });
  };

  const candidateCyclePills = useMemo(() => {
    if (!focusedCell) return [];
    const avail = focusedCell.available_cycles || [];
    if (avail.length <= 10) return avail;
    const step = Math.max(1, Math.floor((avail.length - 1) / 8));
    const sampled = new Set(focusedCell.default_dqdv_cycles || []);
    for (let i = 0; i < avail.length; i += step) {
      sampled.add(avail[i]);
    }
    sampled.add(avail[avail.length - 1]);
    return Array.from(sampled).sort((a, b) => a - b);
  }, [focusedCell]);

  const { traces, layout } = useMemo(() => {
    const plotTraces = [];

    if (focusCellId === "ALL") {
      cells.forEach((cell) => {
        const baseColor = cellColorMap[cell.cell_id] || "#0284c7";
        const rep = cell.default_dqdv_cycles || [];
        const pair = rep.length >= 2 ? [rep[0], rep[rep.length - 1]] : rep;

        pair.forEach((cyc, idx) => {
          const curve =
            customDqdvMap[`${cell.cell_id}:${direction}:${cyc}`] ||
            cell.dqdv_curves?.find((d) => d.cycle_count === cyc && d.direction === direction);
          if (!curve || !curve.voltage_v?.length) return;

          const yVals = absMagnitude
            ? curve.dqdv_mah_v.map((v) => Math.abs(v))
            : curve.dqdv_mah_v;

          plotTraces.push({
            x: curve.voltage_v,
            y: yVals,
            type: "scatter",
            mode: "lines",
            name: `${cell.file_name} · Cyc ${cyc}`,
            line: {
              color: baseColor,
              width: idx === 0 ? 2.3 : 1.8,
              dash: idx === 0 ? "solid" : "dot",
            },
            opacity: idx === 0 ? 1 : 0.8,
            hovertemplate: `<b>${cell.file_name} (Cyc ${cyc})</b><br>V: %{x:.3f} V · dQ/dV: <b>%{y:.1f} mAh/V</b><extra></extra>`,
          });
        });
      });
    } else if (focusedCell) {
      const cyclePalette = plotTheme.isLight
        ? ["#0284c7", "#059669", "#d97706", "#7c3aed", "#e11d48", "#4f46e5"]
        : ["#38bdf8", "#34d399", "#fbbf24", "#c084fc", "#fb7185", "#f97316"];

      selectedCycles.forEach((cyc, idx) => {
        const curve = customDqdvMap[`${focusedCell.cell_id}:${direction}:${cyc}`];
        if (!curve || !curve.voltage_v?.length) return;

        const yVals = absMagnitude
          ? curve.dqdv_mah_v.map((v) => Math.abs(v))
          : curve.dqdv_mah_v;

        plotTraces.push({
          x: curve.voltage_v,
          y: yVals,
          type: "scatter",
          mode: "lines",
          name: `Cycle ${cyc} (${direction})`,
          line: {
            color: cyclePalette[idx % cyclePalette.length],
            width: 2.3,
            dash: DASH_STYLES[idx % DASH_STYLES.length],
          },
          hovertemplate: `<b>Cycle ${cyc}</b><br>V: %{x:.3f} V · dQ/dV: <b>%{y:.1f} mAh/V</b><extra></extra>`,
        });
      });
    }

    return {
      traces: plotTraces,
      layout: {
        autosize: true,
        paper_bgcolor: plotTheme.paperBg,
        plot_bgcolor: plotTheme.plotBg,
        font: { family: "Inter, system-ui, sans-serif", color: plotTheme.fontColor },
        margin: { l: 62, r: 18, t: 24, b: 44 },
        hovermode: "closest",
        hoverlabel: {
          bgcolor: plotTheme.hoverBg,
          bordercolor: plotTheme.hoverBorder,
          font: { family: "JetBrains Mono, monospace", size: 11, color: plotTheme.hoverText },
        },
        xaxis: {
          title: {
            text: "Cell Voltage (V)",
            font: { size: 11.5, color: plotTheme.axisTitleColor },
          },
          gridcolor: plotTheme.gridColor,
          linecolor: plotTheme.lineColor,
          mirror: true,
          ticks: "outside",
          tickcolor: plotTheme.lineColor,
          zerolinecolor: plotTheme.zeroLineColor,
          tickfont: { family: "JetBrains Mono, monospace", size: 10.5, color: plotTheme.tickColor },
        },
        yaxis: {
          title: {
            text: absMagnitude ? "|dQ/dV| (mAh / V)" : "dQ/dV (mAh / V)",
            font: { size: 11.5, color: plotTheme.axisTitleColor },
          },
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
  }, [
    focusCellId,
    cells,
    focusedCell,
    selectedCycles,
    direction,
    absMagnitude,
    cellColorMap,
    customDqdvMap,
    plotTheme,
  ]);

  return (
    <div className={`vq-panel vq-plot-card ${isThreeCol ? "" : "full-span"}`}>
      <div className="vq-plot-header wrap">
        <div className="vq-plot-heading">
          <span className="vq-plot-icon purple">
            <Waves size={15} />
          </span>
          <div>
            <h3>Differential Capacity (dQ/dV)</h3>
            <span className="vq-plot-sub">5 mV Savitzky-Golay redox peak evolution</span>
          </div>
        </div>

        <div className="vq-plot-controls">
          {isLoadingDqdv && <Loader2 size={13} className="spin text-accent" />}

          <label className="vq-select-pill">
            <span>Cell:</span>
            <select value={focusCellId} onChange={(e) => setFocusCellId(e.target.value)}>
              <option value="ALL">All Plotted (Early vs Late)</option>
              {cells.map((c) => (
                <option key={c.cell_id} value={c.cell_id}>
                  {c.file_name}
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
              className={absMagnitude ? "active" : ""}
              onClick={() => setAbsMagnitude(true)}
            >
              |dQ/dV|
            </button>
            <button
              type="button"
              className={!absMagnitude ? "active" : ""}
              onClick={() => setAbsMagnitude(false)}
            >
              Signed
            </button>
          </div>
        </div>
      </div>

      {focusedCell && candidateCyclePills.length > 0 && (
        <div className="vq-cycle-strip">
          <span className="vq-cycle-label">Cycles:</span>
          {candidateCyclePills.map((cyc) => {
            const active = selectedCycles.includes(cyc);
            return (
              <button
                key={cyc}
                type="button"
                className={`vq-cycle-pill mono ${active ? "selected" : ""}`}
                onClick={() => toggleCyclePill(cyc)}
              >
                Cyc {cyc}
              </button>
            );
          })}
        </div>
      )}

      <div className={`vq-plot-canvas ${isThreeCol ? "" : "tall"}`}>
        {traces.length > 0 ? (
          <PlotlyChart data={traces} layout={layout} />
        ) : (
          <div className="vq-empty-plot">
            Insufficient voltage sweep (&lt;40 mV) in {direction} step. Switch to{" "}
            {direction === "DCHG" ? "CHG" : "DCHG"}.
          </div>
        )}
      </div>
    </div>
  );
}
