import { DEFAULTS } from "@bdf/constants";
import { dqdvRequestSchema, exportFormatSchema, ingestOptionsSchema } from "@bdf/validation";

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const API_PREFIX = `${RAW_BASE}/api/v1`;

async function parseJsonOrThrow(res) {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        message = typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }
  return res.json();
}

export async function ingestCyclerBatch(files, options = {}) {
  const parsedOpts = ingestOptionsSchema.parse({
    pulseWindowS: options.pulseWindowS ?? DEFAULTS.pulseWindowS,
    dqdvVStep: options.dqdvVStep ?? DEFAULTS.dqdvVoltageStepV,
  });

  const formData = new FormData();
  for (const file of files) {
    formData.append("files", file);
  }
  formData.append("pulse_window_s", String(parsedOpts.pulseWindowS));
  formData.append("dqdv_v_step", String(parsedOpts.dqdvVStep));

  const res = await fetch(`${API_PREFIX}/batches/ingest`, {
    method: "POST",
    body: formData,
  });
  return parseJsonOrThrow(res);
}

export async function fetchDemoBatch(pulseWindowS = DEFAULTS.pulseWindowS) {
  const res = await fetch(
    `${API_PREFIX}/batches/demo?pulse_window_s=${encodeURIComponent(pulseWindowS)}`,
    { method: "POST" }
  );
  return parseJsonOrThrow(res);
}

export async function updateBatchPulseWindow(batchId, pulseWindowS) {
  const res = await fetch(
    `${API_PREFIX}/batches/${encodeURIComponent(batchId)}/dcir?pulse_window_s=${encodeURIComponent(
      pulseWindowS
    )}`,
    { method: "PATCH" }
  );
  return parseJsonOrThrow(res);
}

export async function fetchCustomDqdvCurves({ batchId, cellId, cycles, direction = "DCHG", vStep }) {
  const valid = dqdvRequestSchema.parse({
    batchId,
    cellId,
    cycles,
    direction,
    vStep: vStep ?? DEFAULTS.dqdvVoltageStepV,
  });

  const res = await fetch(`${API_PREFIX}/batches/${encodeURIComponent(valid.batchId)}/dqdv`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      cell_id: valid.cellId,
      cycles: valid.cycles,
      direction: valid.direction,
      v_step: valid.vStep,
    }),
  });
  return parseJsonOrThrow(res);
}

export async function triggerBatchExportDownload(batchId, format, cellId = null) {
  const fmt = exportFormatSchema.parse(format);
  const query = cellId ? `?cell_id=${encodeURIComponent(cellId)}` : "";
  const url = `${API_PREFIX}/batches/${encodeURIComponent(batchId)}/export/${fmt}${query}`;

  const res = await fetch(url);
  if (!res.ok) {
    await parseJsonOrThrow(res);
  }

  const disposition = res.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const fallbackName = `bdf_export_${batchId.slice(0, 8)}.${fmt}`;
  const filename = match?.[1] || fallbackName;

  const blob = await res.blob();
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1500);

  return filename;
}
