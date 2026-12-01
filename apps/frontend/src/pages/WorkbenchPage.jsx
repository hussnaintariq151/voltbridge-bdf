import { useState } from "react";
import {
  AlertTriangle,
  Columns3,
  LayoutGrid,
  Moon,
  RotateCcw,
  Sun,
  X,
} from "lucide-react";
import logoUrl from "../assets/logo.svg";
import DropzonePanel from "../components/DropzonePanel";
import ExportBar from "../components/ExportBar";
import CellComparisonTable from "../components/CellComparisonTable";
import CapacityPlot from "../components/CapacityPlot";
import DcirPlot from "../components/DcirPlot";
import DqdvPlot from "../components/DqdvPlot";
import { useBatchWorkbench } from "../hooks/useBatchWorkbench";
import { useTheme } from "../hooks/useTheme";

export default function WorkbenchPage() {
  const { theme, toggleTheme, palette, plotTheme } = useTheme();
  // Default to "3col" so all 3 plots + sortable table fit in a single pitch viewport!
  const [gridMode, setGridMode] = useState("3col"); // "3col" | "2plus1"

  const {
    batch,
    activeCells,
    visibleCellIds,
    cellColorMap,
    customDqdvMap,
    isLoading,
    uploadProgress,
    isUpdatingPulse,
    isLoadingDqdv,
    exportingFormat,
    errorMsg,
    toastMsg,
    setErrorMsg,
    handleFilesDrop,
    handleLoadDemo,
    toggleCellVisibility,
    soloCell,
    showAllCells,
    handlePulseWindowChange,
    ensureDqdvCurves,
    handleExport,
    resetWorkbench,
  } = useBatchWorkbench(palette);

  return (
    <div className="vq-app-shell">
      {/* Voltaiq Enterprise Deep-Navy Command Header */}
      <header className="vq-navbar">
        <div className="vq-navbar-inner">
          <div className="vq-brand">
            <img src={logoUrl} alt="VoltBridge" className="vq-brand-logo" />
            <div className="vq-brand-text">
              <div className="vq-brand-title">
                VoltBridge <span className="vq-suite-badge">BATTERY INTELLIGENCE</span>
              </div>
              <div className="vq-brand-sub">
                Multi-Cycler BDF Harmonizer · Arbin · Neware · BioLogic · Maccor
              </div>
            </div>
          </div>

          <div className="vq-navbar-controls">
            {batch && (
              <div className="vq-nav-layout-toggle" title="Switch plot grid layout">
                <button
                  type="button"
                  className={gridMode === "3col" ? "active" : ""}
                  onClick={() => setGridMode("3col")}
                >
                  <Columns3 size={13} />
                  <span>3-Plot Pitch</span>
                </button>
                <button
                  type="button"
                  className={gridMode === "2plus1" ? "active" : ""}
                  onClick={() => setGridMode("2plus1")}
                >
                  <LayoutGrid size={13} />
                  <span>2+1 Detail</span>
                </button>
              </div>
            )}

            <button
              type="button"
              className="vq-nav-btn"
              onClick={toggleTheme}
              title="Switch between Voltaiq Publication Light and Lab Dark mode"
            >
              {theme === "light" ? <Moon size={14} /> : <Sun size={14} />}
              <span>{theme === "light" ? "Dark Mode" : "Light Mode"}</span>
            </button>

            {batch && (
              <button type="button" className="vq-nav-btn subtle" onClick={resetWorkbench}>
                <RotateCcw size={13} />
                <span>Reset</span>
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="vq-workspace">
        {/* Error Alert */}
        {errorMsg && (
          <div className="vq-alert error">
            <div className="vq-alert-body">
              <AlertTriangle size={16} />
              <span>{errorMsg}</span>
            </div>
            <button type="button" className="vq-alert-close" onClick={() => setErrorMsg(null)}>
              <X size={15} />
            </button>
          </div>
        )}

        {/* Spoofed / Corrupted File Warning */}
        {batch?.rejected_files?.length > 0 && (
          <div className="vq-alert warn">
            <div className="vq-alert-body">
              <AlertTriangle size={16} />
              <span>
                Excluded {batch.rejected_files.length} spoofed/invalid file(s):{" "}
                {batch.rejected_files
                  .map((r) => `${r.file_name} (${r.detected_vendor})`)
                  .join(", ")}
              </span>
            </div>
          </div>
        )}

        {!batch ? (
          <DropzonePanel
            compact={false}
            isLoading={isLoading}
            uploadProgress={uploadProgress}
            onFilesDrop={(files) => handleFilesDrop(files, { appendToCurrent: false })}
            onLoadDemo={handleLoadDemo}
          />
        ) : (
          <div className="vq-studio-stack">
            {/* Telemetry + One-Click BDF Export Ribbon */}
            <ExportBar
              batch={batch}
              exportingFormat={exportingFormat}
              onExport={handleExport}
            />

            {/* Compact Multi-Cycler Drop Bar (appends onto current cohort, use Reset to clear) */}
            <DropzonePanel
              compact={true}
              isLoading={isLoading}
              uploadProgress={uploadProgress}
              onFilesDrop={(files) => handleFilesDrop(files, { appendToCurrent: true })}
              onLoadDemo={handleLoadDemo}
            />

            {/* 3 Instant Interactive Publication Plots */}
            <section
              className={`vq-plots-grid ${gridMode === "3col" ? "three-col" : "two-plus-one"}`}
            >
              <CapacityPlot
                cells={activeCells}
                cellColorMap={cellColorMap}
                plotTheme={plotTheme}
              />

              <DcirPlot
                cells={activeCells}
                cellColorMap={cellColorMap}
                pulseWindowS={batch.pulse_window_s}
                isUpdatingPulse={isUpdatingPulse}
                onPulseWindowChange={handlePulseWindowChange}
                plotTheme={plotTheme}
              />

              <DqdvPlot
                cells={activeCells}
                cellColorMap={cellColorMap}
                customDqdvMap={customDqdvMap}
                isLoadingDqdv={isLoadingDqdv}
                onRequestCycles={ensureDqdvCurves}
                plotTheme={plotTheme}
                isThreeCol={gridMode === "3col"}
              />
            </section>

            {/* Sortable Voltaiq Cell Cohort & KPI Comparison Table */}
            <CellComparisonTable
              cells={batch.cells}
              visibleCellIds={visibleCellIds}
              cellColorMap={cellColorMap}
              onToggleCell={toggleCellVisibility}
              onSoloCell={soloCell}
              onShowAllCells={showAllCells}
              onExportSingleCell={handleExport}
            />
          </div>
        )}
      </main>

      {toastMsg && <div className="vq-toast">{toastMsg}</div>}
    </div>
  );
}
