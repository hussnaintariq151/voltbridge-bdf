"""Quick CLI inspector to run the VoltBridge engine on any local cycler files."""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.services.adapters import ingest_file
from src.services.analytics_engine import analyze_cell_dataframe


def inspect_paths(paths: list[str]) -> None:
    for idx, fp in enumerate(paths, start=1):
        vendor, df = ingest_file(fp)
        cell = analyze_cell_dataframe(
            cell_id=f"cell_{idx:02d}",
            file_name=os.path.basename(fp),
            vendor=vendor,
            df=df,
        )
        m = cell.metrics
        chg_dcir = sum(1 for p in cell.dcir_points if p.direction == "CHG")
        dchg_dcir = sum(1 for p in cell.dcir_points if p.direction == "DCHG")
        print(f"\n=== [{cell.vendor}] {cell.file_name} ===")
        print(f"  Rows         : {cell.row_count:,} | Total Cycles: {cell.total_cycles}")
        print(f"  V Range      : {m.voltage_min_v:.4f} V .. {m.voltage_max_v:.4f} V")
        print(f"  I Range      : {m.current_min_a:.6f} A .. {m.current_max_a:.6f} A")
        print(f"  Initial Q0   : {m.initial_dchg_mah} mAh -> Final Q: {m.final_dchg_mah} mAh")
        print(f"  Retention    : {m.retention_pct}% | Mean CE: {m.mean_ce_pct}%")
        print(
            f"  DCIR Points  : DCHG={dchg_dcir}, CHG={chg_dcir} | "
            f"Init={m.initial_dcir_mohm} mOhm -> End={m.final_dcir_mohm} mOhm (Delta={m.dcir_growth_pct}%)"
        )
        print(
            f"  dQ/dV Curves : {[(d.cycle_count, d.direction, len(d.voltage_v)) for d in cell.dqdv_curves]}"
        )


if __name__ == "__main__":
    inspect_paths(sys.argv[1:])
