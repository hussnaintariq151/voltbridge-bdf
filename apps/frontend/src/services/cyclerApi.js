import { DEFAULTS } from "@bdf/constants";
import { dqdvRequestSchema, exportFormatSchema, ingestOptionsSchema } from "@bdf/validation";

const RAW_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/+$/, "");
const API_PREFIX = `${RAW_BASE}/api/v1`;

// Vercel Serverless max request body is 4.5 MB; enforce 4.35 MB safety ceiling on hosted domains
const VERCEL_SAFE_MAX_BYTES = 4.35 * 1024 * 1024;

function isLocalhostRuntime() {
  if (typeof window === "undefined") return false;
  const h = window.location.hostname;
  return h === "localhost" || h === "127.0.0.1";
}

async function maybeGzipFile(file) {
  const lower = file.name.toLowerCase();
  const alreadyCompressed = lower.endsWith(".ndax") || lower.endsWith(".parquet") || lower.endsWith(".zip");

  // Compress text/binary cycler files (.txt, .mpt, .res, .nda, .mpr, .csv) when > 200 KB
  if (
    typeof CompressionStream === "function" &&
    !alreadyCompressed &&
    file.size > 200 * 1024
  ) {
    try {
      const compressedStream = file.stream().pipeThrough(new CompressionStream("gzip"));
      const gzBlob = await new Response(compressedStream).blob();
      if (gzBlob.size < file.size * 0.92) {
        return { blob: gzBlob, isGzipped: true };
      }
    } catch {
      // Fallback to raw file if CompressionStream fails
    }
  }
  return { blob: file, isGzipped: false };
}

async function parseJsonOrThrow(res, contextLabel = "") {
  if (!res.ok) {
    if (res.status === 413) {
      throw new Error(
        `${contextLabel ? `${contextLabel}: ` : ""}File exceeds Vercel's 4.5 MB serverless upload limit. Use a smaller cycler file (e.g. 1–3 MB .res / .ndax / .mpt) on Vercel, or run locally for larger files.`
      );
    }
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) {
        message =
          typeof errBody.detail === "string" ? errBody.detail : JSON.stringify(errBody.detail);
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(contextLabel ? `${contextLabel}: ${message}` : message);
  }
  return res.json();
}

/**
 * Uploads a SINGLE cycler file (with automatic browser gzip compression) to avoid
 * Vercel Serverless 413 multi-file payload errors.
 */
export async function ingestSingleCyclerFile(file, options = {}) {
  const parsedOpts = ingestOptionsSchema.parse({
    pulseWindowS: options.pulseWindowS ?? DEFAULTS.pulseWindowS,
    dqdvVStep: options.dqdvVStep ?? DEFAULTS.dqdvVoltageStepV,
  });

  const { blob, isGzipped } = await maybeGzipFile(file);

  if (!isLocalhostRuntime() && blob.size > VERCEL_SAFE_MAX_BYTES) {
    const mbRaw = (file.size / (1024 * 1024)).toFixed(1);
    const mbSent = (blob.size / (1024 * 1024)).toFixed(1);
    throw new Error(
      `${file.name} (${mbRaw} MB raw / ${mbSent} MB compressed) exceeds Vercel's 4.5 MB single-file serverless limit. Pick a 1–3 MB sample file for cloud demo, or run locally for large binary files.`
    );
  }

  const formData = new FormData();
  const uploadName = isGzipped ? `${file.name}.gz` : file.name;
  formData.append("files", blob, uploadName);
  formData.append("original_filename", file.name);
  formData.append("is_gzipped", isGzipped ? "true" : "false");
  formData.append("pulse_window_s", String(parsedOpts.pulseWindowS));
  formData.append("dqdv_v_step", String(parsedOpts.dqdvVStep));
  if (options.appendToBatchId) {
    formData.append("append_to_batch_id", options.appendToBatchId);
  }

  const res = await fetch(`${API_PREFIX}/batches/ingest`, {
    method: "POST",
    body: formData,
  });
  return parseJsonOrThrow(res, file.name);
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

function triggerClientBlobDownload(blob, filename) {
  const objectUrl = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(objectUrl), 1500);
}

export async function triggerBatchExportDownload(
  batchId,
  format,
  cellId = null,
  fallbackBatchObj = null
) {
  const fmt = exportFormatSchema.parse(format);
  const query = cellId ? `?cell_id=${encodeURIComponent(cellId)}` : "";
  const url = `${API_PREFIX}/batches/${encodeURIComponent(batchId)}/export/${fmt}${query}`;

  const res = await fetch(url);
  if (!res.ok) {
    // Graceful client-side JSON export fallback if serverless /tmp rotated across instances
    if (fmt === "json" && fallbackBatchObj) {
      const payload = cellId
        ? fallbackBatchObj.cells.find((c) => c.cell_id === cellId) || fallbackBatchObj
        : fallbackBatchObj;
      const fname = `bdf_summary_${batchId.slice(0, 8)}.json`;
      const jsonBlob = new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json;charset=utf-8",
      });
      triggerClientBlobDownload(jsonBlob, fname);
      return fname;
    }
    await parseJsonOrThrow(res);
  }

  const disposition = res.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const fallbackName = `bdf_export_${batchId.slice(0, 8)}.${fmt}`;
  const filename = match?.[1] || fallbackName;

  const blob = await res.blob();
  triggerClientBlobDownload(blob, filename);
  return filename;
}
