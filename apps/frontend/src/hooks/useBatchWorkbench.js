import { useCallback, useMemo, useState } from "react";
import { DEFAULTS, TRACE_PALETTE } from "@bdf/constants";
import { validateDroppedFiles } from "@bdf/validation";
import {
  fetchCustomDqdvCurves,
  fetchDemoBatch,
  ingestSingleCyclerFile,
  triggerBatchExportDownload,
  updateBatchPulseWindow,
} from "../services/cyclerApi";

export function useBatchWorkbench(palette = TRACE_PALETTE) {
  const [batch, setBatch] = useState(null);
  const [visibleCellIds, setVisibleCellIds] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(null); // { current, total, fileName }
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
    }, 3500);
  }, []);

  const applyNewBatch = useCallback((data) => {
    const taggedCells = (data.cells || []).map((c) => ({
      ...c,
      _serverBatchId: data.batch_id,
      _serverCellId: c.cell_id,
    }));
    setBatch({ ...data, cells: taggedCells });
    setVisibleCellIds(taggedCells.map((c) => c.cell_id));

    const seeded = {};
    for (const cell of taggedCells) {
      for (const curve of cell.dqdv_curves || []) {
        seeded[`${cell.cell_id}:${curve.direction}:${curve.cycle_count}`] = curve;
      }
    }
    setCustomDqdvMap(seeded);
  }, []);

  /**
   * Sequential One-by-One file ingestion:
   * Sends each file in its own gzipped HTTP request so multi-file drops never trigger
   * Vercel's 4.5 MB 413 Payload Too Large error, appending each cell live onto the charts.
   */
  const handleFilesDrop = useCallback(
    async (rawFiles, { appendToCurrent = false } = {}) => {
      setErrorMsg(null);
      const check = validateDroppedFiles(rawFiles);
      if (!check.valid) {
        setErrorMsg(check.errors.join(" "));
        return;
      }

      setIsLoading(true);
      const pulseWin = batch?.pulse_window_s ?? DEFAULTS.pulseWindowS;

      let workingBatchId = appendToCurrent && batch ? batch.batch_id : null;
      let accumulatedCells = appendToCurrent && batch ? [...batch.cells] : [];
      let accumulatedRejected = appendToCurrent && batch ? [...(batch.rejected_files || [])] : [];
      let totalProcessingMs = 0;
      const perFileErrors = [...check.errors];

      try {
        for (let i = 0; i < check.files.length; i++) {
          const file = check.files[i];
          setUploadProgress({
            current: i + 1,
            total: check.files.length,
            fileName: file.name,
          });

          try {
            const resp = await ingestSingleCyclerFile(file, {
              pulseWindowS: pulseWin,
              appendToBatchId: workingBatchId,
            });

            if (!workingBatchId) {
              workingBatchId = resp.batch_id;
            }
            totalProcessingMs += resp.processing_ms || 0;

            // Extract the newly added cell from server response (last cell in resp.cells)
            const latestServerCell = resp.cells[resp.cells.length - 1];
            if (latestServerCell) {
              const uiIndex = accumulatedCells.length + 1;
              const uiCellId = `cell_${String(uiIndex).padStart(2, "0")}`;
              const normalizedCell = {
                ...latestServerCell,
                cell_id: uiCellId,
                _serverBatchId: resp.batch_id,
                _serverCellId: latestServerCell.cell_id,
                dqdv_curves: (latestServerCell.dqdv_curves || []).map((d) => ({
                  ...d,
                  cell_id: uiCellId,
                })),
              };
              accumulatedCells = [...accumulatedCells, normalizedCell];

              const mergedRows = accumulatedCells.reduce((s, c) => s + (c.row_count || 0), 0);
              const liveBatch = {
                batch_id: workingBatchId,
                created_at: resp.created_at,
                processing_ms: totalProcessingMs,
                bdf_schema_version: resp.bdf_schema_version,
                pulse_window_s: resp.pulse_window_s,
                dqdv_v_step: resp.dqdv_v_step,
                total_files: accumulatedCells.length,
                total_rows: mergedRows,
                cells: accumulatedCells,
                rejected_files: accumulatedRejected,
              };

              setBatch(liveBatch);
              setVisibleCellIds((prev) =>
                appendToCurrent || i > 0
                  ? Array.from(new Set([...prev, uiCellId]))
                  : [uiCellId]
              );
              setCustomDqdvMap((prev) => {
                const base = !appendToCurrent && i === 0 ? {} : { ...prev };
                for (const curve of normalizedCell.dqdv_curves || []) {
                  base[`${uiCellId}:${curve.direction}:${curve.cycle_count}`] = curve;
                }
                return base;
              });
            }

            if (resp.rejected_files?.length) {
              const newRej = resp.rejected_files[resp.rejected_files.length - 1];
              if (
                newRej &&
                !accumulatedRejected.some((r) => r.file_name === newRej.file_name)
              ) {
                accumulatedRejected = [...accumulatedRejected, newRej];
              }
            }
          } catch (fileErr) {
            perFileErrors.push(fileErr.message || `${file.name}: Upload failed`);
          }
        }

        if (perFileErrors.length > 0) {
          setErrorMsg(perFileErrors.join(" | "));
        }
        if (accumulatedCells.length > 0) {
          showToast(
            `Harmonized ${accumulatedCells.length} cycler file${
              accumulatedCells.length > 1 ? "s" : ""
            } in ${Math.round(totalProcessingMs)} ms`
          );
        }
      } finally {
        setIsLoading(false);
        setUploadProgress(null);
      }
    },
    [batch, showToast]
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
      setErrorMsg(err.message || "Could not load demo batch.");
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
        applyNewBatch(updated);
      } catch (err) {
        setErrorMsg(err.message || "Failed to update DCIR pulse window.");
      } finally {
        setIsUpdatingPulse(false);
      }
    },
    [batch, applyNewBatch]
  );

  const ensureDqdvCurves = useCallback(
    async (cellId, cycles, direction = "DCHG") => {
      if (!batch || !cellId || !cycles?.length) return;
      const missing = cycles.filter((cyc) => !customDqdvMap[`${cellId}:${direction}:${cyc}`]);
      if (missing.length === 0) return;

      const targetCell = batch.cells.find((c) => c.cell_id === cellId);
      const serverBatchId = targetCell?._serverBatchId || batch.batch_id;
      const serverCellId = targetCell?._serverCellId || cellId;

      setIsLoadingDqdv(true);
      try {
        const fetched = await fetchCustomDqdvCurves({
          batchId: serverBatchId,
          cellId: serverCellId,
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
            next[`${cellId}:${curve.direction}:${curve.cycle_count}`] = {
              ...curve,
              cell_id: cellId,
            };
          }
          return next;
        });
      } catch {
        // Mark attempted cycles so UI does not retry in a loop if serverless cache expired
        setCustomDqdvMap((prev) => {
          const next = { ...prev };
          for (const cyc of missing) {
            next[`${cellId}:${direction}:${cyc}`] = { empty: true, voltage_v: [], dqdv_mah_v: [] };
          }
          return next;
        });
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

      const targetCell = cellId ? batch.cells.find((c) => c.cell_id === cellId) : null;
      const exportBatchId = targetCell?._serverBatchId || batch.batch_id;
      const exportCellId = targetCell?._serverCellId || cellId;

      try {
        const fname = await triggerBatchExportDownload(
          exportBatchId,
          format,
          exportCellId,
          batch
        );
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
  };
}
