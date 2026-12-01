import { useCallback, useEffect, useMemo, useState } from "react";

// High-contrast JES / Voltaiq publication palette for Light mode
export const LIGHT_TRACE_PALETTE = [
  "#0284c7", // Voltaiq Cobalt
  "#059669", // Emerald Teal
  "#d97706", // Deep Amber
  "#7c3aed", // Royal Violet
  "#e11d48", // Crimson Rose
  "#4f46e5", // Indigo
  "#0d9488", // Cyan-Teal
  "#ea580c", // Burnt Orange
];

// Luminous high-contrast palette for Dark Lab mode
export const DARK_TRACE_PALETTE = [
  "#38bdf8",
  "#34d399",
  "#fbbf24",
  "#c084fc",
  "#fb7185",
  "#818cf8",
  "#2dd4bf",
  "#fb923c",
];

export function useTheme() {
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem("voltbridge_theme") || "light";
    } catch {
      return "light";
    }
  });

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    try {
      localStorage.setItem("voltbridge_theme", theme);
    } catch {
      // ignore storage errors
    }
  }, [theme]);

  const toggleTheme = useCallback(() => {
    setTheme((prev) => (prev === "light" ? "dark" : "light"));
  }, []);

  const palette = useMemo(
    () => (theme === "light" ? LIGHT_TRACE_PALETTE : DARK_TRACE_PALETTE),
    [theme]
  );

  const plotTheme = useMemo(() => {
    if (theme === "light") {
      return {
        isLight: true,
        paperBg: "#ffffff",
        plotBg: "#ffffff",
        fontColor: "#1e293b",
        axisTitleColor: "#475569",
        tickColor: "#334155",
        gridColor: "#e2e8f0",
        lineColor: "#cbd5e1",
        zeroLineColor: "#cbd5e1",
        hoverBg: "#0f172a",
        hoverBorder: "#1e293b",
        hoverText: "#f8fafc",
        eolColor: "#e11d48",
      };
    }
    return {
      isLight: false,
      paperBg: "transparent",
      plotBg: "transparent",
      fontColor: "#cbd5e1",
      axisTitleColor: "#94a3b8",
      tickColor: "#94a3b8",
      gridColor: "rgba(148, 163, 184, 0.10)",
      lineColor: "rgba(148, 163, 184, 0.22)",
      zeroLineColor: "rgba(148, 163, 184, 0.20)",
      hoverBg: "#0f172a",
      hoverBorder: "#334155",
      hoverText: "#f8fafc",
      eolColor: "#fb7185",
    };
  }, [theme]);

  return { theme, setTheme, toggleTheme, palette, plotTheme };
}
