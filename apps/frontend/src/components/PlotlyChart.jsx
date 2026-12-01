import { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";

const DEFAULT_CONFIG = {
  responsive: true,
  displaylogo: false,
  modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d"],
  toImageButtonOptions: {
    format: "png",
    width: 1400,
    height: 800,
    scale: 2,
  },
};

export default function PlotlyChart({ data, layout, config, style, className = "" }) {
  const containerRef = useRef(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const mergedConfig = { ...DEFAULT_CONFIG, ...config };
    Plotly.react(el, data, layout, mergedConfig);

    const resizeObserver = new ResizeObserver(() => {
      if (containerRef.current) {
        Plotly.Plots.resize(containerRef.current);
      }
    });
    resizeObserver.observe(el);

    return () => {
      resizeObserver.disconnect();
    };
  }, [data, layout, config]);

  useEffect(() => {
    const el = containerRef.current;
    return () => {
      if (el) {
        Plotly.purge(el);
      }
    };
  }, []);

  return (
    <div
      ref={containerRef}
      className={className}
      style={{ width: "100%", height: "100%", minHeight: "260px", ...style }}
    />
  );
}
