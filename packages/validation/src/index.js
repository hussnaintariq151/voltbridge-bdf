import { z } from "zod";
import { DEFAULTS, EXPORT_FORMATS } from "@bdf/constants";

export const ingestOptionsSchema = z.object({
  pulseWindowS: z
    .number()
    .min(0.1, "Pulse window must be >= 0.1s")
    .max(120, "Pulse window must be <= 120s")
    .default(DEFAULTS.pulseWindowS),
  dqdvVStep: z
    .number()
    .min(0.001, "Voltage step must be >= 1 mV")
    .max(0.05, "Voltage step must be <= 50 mV")
    .default(DEFAULTS.dqdvVoltageStepV),
});

export const dqdvRequestSchema = z.object({
  batchId: z.string().min(4),
  cellId: z.string().min(1),
  cycles: z.array(z.number().int().min(0)).min(1).max(12),
  direction: z.enum(["DCHG", "CHG"]).default("DCHG"),
  vStep: z.number().min(0.001).max(0.05).default(DEFAULTS.dqdvVoltageStepV),
});

export const exportFormatSchema = z.enum([
  EXPORT_FORMATS.PARQUET,
  EXPORT_FORMATS.CSV,
  EXPORT_FORMATS.JSON,
]);

/**
 * Validates dropped File objects before uploading to FastAPI.
 * Note: Magic-byte vendor verification happens deterministically on the backend,
 * so extensions are NOT overly restricted if a user drops a raw cycler file.
 */
export function validateDroppedFiles(files) {
  const list = Array.from(files || []);
  const errors = [];

  if (list.length === 0) {
    return { valid: false, files: [], errors: ["Drop at least 1 cycler data file."] };
  }

  if (list.length > DEFAULTS.maxFilesPerBatch) {
    errors.push(`Maximum ${DEFAULTS.maxFilesPerBatch} files allowed per batch.`);
  }

  const maxBytes = DEFAULTS.maxFileSizeMb * 1024 * 1024;
  const accepted = [];

  for (const file of list.slice(0, DEFAULTS.maxFilesPerBatch)) {
    if (file.size < 16) {
      errors.push(`${file.name}: File is empty or smaller than 16 bytes.`);
      continue;
    }
    if (file.size > maxBytes) {
      errors.push(`${file.name}: Exceeds ${DEFAULTS.maxFileSizeMb} MB limit.`);
      continue;
    }
    accepted.push(file);
  }

  return {
    valid: accepted.length > 0,
    files: accepted,
    errors,
  };
}
