from __future__ import annotations

import json
import shutil
from pathlib import Path

import polars as pl

from src.config.settings import settings
from src.models.schemas import BatchAnalysisResponse

MAX_CACHED_BATCHES = 25


class BatchStore:
    """
    Lightweight disk-backed store caching canonical Polars Parquet frames and JSON summaries
    per uploaded batch for sub-20ms interactive dQ/dV slicing and one-click BDF exports.
    """

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or settings.TMP_BATCH_DIR
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _batch_dir(self, batch_id: str) -> Path:
        safe_id = "".join(c for c in batch_id if c.isalnum() or c in ("-", "_"))
        if not safe_id:
            raise ValueError("Invalid batch_id")
        return self.base_dir / safe_id

    def create_batch_dir(self, batch_id: str) -> Path:
        self._prune_old_batches()
        bdir = self._batch_dir(batch_id)
        bdir.mkdir(parents=True, exist_ok=True)
        return bdir

    def save_canonical_df(self, batch_id: str, cell_id: str, df: pl.DataFrame) -> Path:
        bdir = self._batch_dir(batch_id)
        bdir.mkdir(parents=True, exist_ok=True)
        out_path = bdir / f"{cell_id}.canonical.parquet"
        df.write_parquet(out_path, compression="zstd")
        return out_path

    def load_canonical_df(self, batch_id: str, cell_id: str) -> pl.DataFrame:
        safe_cell = "".join(c for c in cell_id if c.isalnum() or c in ("-", "_"))
        path = self._batch_dir(batch_id) / f"{safe_cell}.canonical.parquet"
        if not path.is_file():
            raise FileNotFoundError(f"Cell '{cell_id}' not found in batch '{batch_id}'.")
        return pl.read_parquet(path)

    def save_summary(self, batch: BatchAnalysisResponse) -> Path:
        bdir = self._batch_dir(batch.batch_id)
        bdir.mkdir(parents=True, exist_ok=True)
        summary_path = bdir / "summary.json"
        summary_path.write_text(batch.model_dump_json(indent=2), encoding="utf-8")
        return summary_path

    def load_summary(self, batch_id: str) -> BatchAnalysisResponse:
        summary_path = self._batch_dir(batch_id) / "summary.json"
        if not summary_path.is_file():
            raise FileNotFoundError(f"Batch '{batch_id}' not found or expired.")
        raw = json.loads(summary_path.read_text(encoding="utf-8"))
        return BatchAnalysisResponse.model_validate(raw)

    def _prune_old_batches(self) -> None:
        dirs = [p for p in self.base_dir.iterdir() if p.is_dir()]
        if len(dirs) <= MAX_CACHED_BATCHES:
            return
        dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        for stale in dirs[MAX_CACHED_BATCHES:]:
            shutil.rmtree(stale, ignore_errors=True)


batch_store = BatchStore()
