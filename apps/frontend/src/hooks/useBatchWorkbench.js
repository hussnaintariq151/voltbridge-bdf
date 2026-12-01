import { useCallback, useMemo, useState } from "react";
import { DEFAULTS, TRACE_PALETTE } from "@bdf/constants";
import { validateDroppedFiles } from "@bdf/validation";
import {
  fetchCustomDqdvCurves,
  fetchDemoBatch,
  ingestCyclerBatch,
  triggerBatchExportDownload,
  updateBatchPulseWindow,
} from "../services/cyclerApi";

export function useBatchWorkbench(palette = TRACE_PALETTE) {
  const [batch, setBatch] = useState(null);
  const [visibleCellIds, setVisibleCellIds] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isUpdatingPulse, setIsUpdatingPulse] = useState(false);
  const [exportingFormat, setExportingFormat] = useState(null);
  const [errorMsg, setErrorMsg] = useState(null);
  const [toastMsg, setToastMsg] = useState(null);

  const [customDqdvMap, setCustomDqdvMap] = useState({});
  const [isLoadingDqdv, setIsLoadingDqdv] = useState(false);

  const showToast = useCallback((text) => {
    setToastMsg(text);
    setTimeout(() => {
      setToastMsg((prev) => (prev === text ? null : prev));
    }, 3200);
  }, []);

  const applyNewBatch = useCallback((data) => {
    setBatch(data);
    setVisibleCellIds(data.cells.map((c) => c.cell_id));
    const seeded = {};
    for (const cell of data.cells) {
      for (const curve of cell.dqdv_curves || []) {
        seeded[`${cell.cell_id}:${curve.direction}:${curve.cycle_count}`] = curve;
      }
    }
    setCustomDqdvMap(seeded);
  }, []);

  const handleFilesDrop = useCallback(
    async (rawFiles) => {
      setErrorMsg(null);
      const check = validateDroppedFiles(rawFiles);
      if (!check.valid) {
        setErrorMsg(check.errors.join(" "));
        return;
      }
      if (check.errors.length > 0) {
        showToast(check.errors[0]);
      }

      setIsLoading(true);
      try {
        const result = await ingestCyclerBatch(check.files, {
          pulseWindowS: batch?.pulse_window_s ?? DEFAULTS.pulseWindowS,
        });
        applyNewBatch(result);
        showToast(
          `Harmonized ${result.total_files} cycler file${result.total_files > 1 ? "s" : ""} in ${Math.round(
            result.processing_ms
          )} ms`
        );
      } catch (err) {
        setErrorMsg(err.message || "Failed to ingest cycler files.");
      } finally {
        setIsLoading(false);
      }
    },
    [applyNewBatch, batch?.pulse_window_s, showToast]
  );

  const handleLoadDemo = useCallback(async () => {
    setErrorMsg(null);
    setIsLoading(true);
    try {
      const result = await fetchDemoBatch(DEFAULTS.pulseWindowS);
      applyNewBatch(result);
      showToast(
        `Loaded 4-vendor demo batch (${result.total_rows.toLocaleString()} rows) in ${Math.round(
          result.processing_ms
        )} ms`
      );
    } catch (err) {
      setErrorMsg(err.message || "Could not reach FastAPI backend on port 8000.");
    } finally {
      setIsLoading(false);
    }
  }, [applyNewBatch, showToast]);

  const toggleCellVisibility = useCallback((cellId) => {
    setVisibleCellIds((prev) => {
      if (prev.includes(cellId)) {
        return prev.length > 1 ? prev.filter((id) => id !== cellId) : prev;
      }
      return [...prev, cellId];
    });
  }, []);

  const soloCell = useCallback(
    (cellId) => {
      if (!batch) return;
      setVisibleCellIds((prev) => {
        if (prev.length === 1 && prev[0] === cellId) {
          return batch.cells.map((c) => c.cell_id);
        }
        return [cellId];
      });
    },
    [batch]
  );

  const showAllCells = useCallback(() => {
    if (!batch) return;
    setVisibleCellIds(batch.cells.map((c) => c.cell_id));
  }, [batch]);

  const handlePulseWindowChange = useCallback(
    async (newWindowS) => {
      if (!batch || Number(newWindowS) === Number(batch.pulse_window_s)) return;
      setIsUpdatingPulse(true);
      setErrorMsg(null);
      try {
        const updated = await updateBatchPulseWindow(batch.batch_id, Number(newWindowS));
        setBatch(updated);
      } catch (err) {
        setErrorMsg(err.message || "Failed to update DCIR pulse window.");
      } finally {
        setIsUpdatingPulse(false);
      }
    },
    [batch]
  );

  const ensureDqdvCurves = useCallback(
    async (cellId, cycles, direction = "DCHG") => {
      if (!batch || !cellId || !cycles?.length) return;
      const missing = cycles.filter((cyc) => !customDqdvMap[`${cellId}:${direction}:${cyc}`]);
      if (missing.length === 0) return;

      setIsLoadingDqdv(true);
      try {
        const fetched = await fetchCustomDqdvCurves({
          batchId: batch.batch_id,
          cellId,
          cycles: missing,
          direction,
          vStep: batch.dqdv_v_step,
        });
        setCustomDqdvMap((prev) => {
          const next = { ...prev };
          for (const cyc of missing) {
            next[`${cellId}:${direction}:${cyc}`] = { empty: true, voltage_v: [], dqdv_mah_v: [] };
          }
          for (const curve of fetched) {
            next[`${cellId}:${curve.direction}:${curve.cycle_count}`] = curve;
          }
          return next;
        });
      } catch (err) {
        setErrorMsg(err.message || "Could not compute requested dQ/dV curve.");
      } finally {
        setIsLoadingDqdv(false);
      }
    },
    [batch, customDqdvMap]
  );

  const handleExport = useCallback(
    async (format, cellId = null) => {
      if (!batch) return;
      const key = cellId ? `${format}:${cellId}` : format;
      setExportingFormat(key);
      setErrorMsg(null);
      try {
        const fname = await triggerBatchExportDownload(batch.batch_id, format, cellId);
        showToast(`Downloaded ${fname}`);
      } catch (err) {
        setErrorMsg(err.message || `Export (${format.toUpperCase()}) failed.`);
      } finally {
        setExportingFormat(null);
      }
    },
    [batch, showToast]
  );

  const resetWorkbench = useCallback(() => {
    setBatch(null);
    setVisibleCellIds([]);
    setCustomDqdvMap({});
    setErrorMsg(null);
  }, []);

  const cellColorMap = useMemo(() => {
    const map = {};
    (batch?.cells || []).forEach((c, idx) => {
      map[c.cell_id] = palette[idx % palette.length];
    });
    return map;
  }, [batch, palette]);

  const activeCells = useMemo(() => {
    if (!batch) return [];
    return batch.cells.filter((c) => visibleCellIds.includes(c.cell_id));
  }, [batch, visibleCellIds]);

  return {
    batch,
    activeCells,
    visibleCellIds,
    cellColorMap,
    customDqdvMap,
    isLoading,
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
  };
}
