import { useMemo, useState } from "react";
import { TrendingDown } from "lucide-react";
import { DEFAULTS } from "@bdf/constants";
import PlotlyChart from "./PlotlyChart";

export default function CapacityPlot({ cells, cellColorMap, plotTheme }) {
  const [metric, setMetric] = useState("retention"); // "retention" | "mah" | "ce"

  const { traces, layout } = useMemo(() => {
    const plotTraces = cells.map((cell) => {
      const pts = (cell.cycle_kpis || []).filter((p) =>
        metric === "ce" ? p.ce_pct != null : p.q_dchg_mah > 1e-6
      );

      const x = pts.map((p) => p.cycle_count);
      const y = pts.map((p) => {
        if (metric === "retention") return p.retention_pct;
        if (metric === "ce") return p.ce_pct;
        return p.q_dchg_mah;
      });

      const unitSuffix = metric === "mah" ? " mAh" : "%";
      const color = cellColorMap[cell.cell_id] || "#0284c7";

      return {
        x,
        y,
        type: "scatter",
        mode: pts.length <= 60 ? "lines+markers" : "lines",
        name: cell.file_name,
        line: { color, width: 2.3 },
        marker: { color, size: 5 },
        hovertemplate: `<b>${cell.file_name}</b><br>Cycle %{x}: <b>%{y:.2f}${unitSuffix}</b><extra></extra>`,
      };
    });

    const yTitle =
      metric === "retention"
        ? "Capacity Retention (%)"
        : metric === "ce"
        ? "Coulombic Efficiency (%)"
        : "Discharge Capacity (mAh)";

    const shapes =
      metric === "retention"
        ? [
            {
              type: "line",
              xref: "paper",
              x0: 0,
              x1: 1,
              yref: "y",
              y0: DEFAULTS.eolRetentionPct,
              y1: DEFAULTS.eolRetentionPct,
              line: { color: plotTheme.eolColor, width: 1.4, dash: "dash" },
            },
          ]
        : [];

    const annotations =
      metric === "retention"
        ? [
            {
              xref: "paper",
              x: 0.99,
              xanchor: "right",
              yref: "y",
              y: DEFAULTS.eolRetentionPct + 1.1,
              text: "80% EoL Limit",
              showarrow: false,
              font: { size: 10, color: plotTheme.eolColor, family: "JetBrains Mono, monospace" },
            },
          ]
        : [];

    return {
      traces: plotTraces,
      layout: {
        autosize: true,
        paper_bgcolor: plotTheme.paperBg,
        plot_bgcolor: plotTheme.plotBg,
        font: { family: "Inter, system-ui, sans-serif", color: plotTheme.fontColor },
        margin: { l: 56, r: 18, t: 24, b: 44 },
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
        shapes,
        annotations,
      },
    };
  }, [cells, cellColorMap, metric, plotTheme]);

  return (
    <div className="vq-panel vq-plot-card">
      <div className="vq-plot-header">
        <div className="vq-plot-heading">
          <span className="vq-plot-icon blue">
            <TrendingDown size={15} />
          </span>
          <div>
            <h3>Capacity Retention</h3>
            <span className="vq-plot-sub">Trapezoidal integration from raw I(t)</span>
          </div>
        </div>

        <div className="vq-segmented">
          <button
            type="button"
            className={metric === "retention" ? "active" : ""}
            onClick={() => setMetric("retention")}
          >
            Retention %
          </button>
          <button
            type="button"
            className={metric === "mah" ? "active" : ""}
            onClick={() => setMetric("mah")}
          >
            Q (mAh)
          </button>
          <button
            type="button"
            className={metric === "ce" ? "active" : ""}
            onClick={() => setMetric("ce")}
          >
            CE %
          </button>
        </div>
      </div>

      <div className="vq-plot-canvas">
        <PlotlyChart data={traces} layout={layout} />
      </div>
    </div>
  );
}
