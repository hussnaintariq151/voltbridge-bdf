from __future__ import annotations

from pathlib import Path

import numpy as np
import polars as pl


def _synthesize_electrochem_trace(
    n_cycles: int,
    q0_ah: float,
    fade_per_cyc: float,
    knee_start: int | None,
    r0_ohm: float,
    r_growth_per_cyc: float,
    i_chg_a: float,
    i_dchg_a: float,
    v_peaks: tuple[float, float],
    temp_base_c: float,
    seed: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """
    Generates realistic galvanostatic Rest -> CC-Chg -> Rest -> CC-DChg traces with
    two-stage redox plateaus (sharp dQ/dV peaks), SEI formation loss, and ohmic DCIR growth.
    """
    rng = np.random.default_rng(seed)
    pts_per_half = 90

    t_list, v_list, i_list, cyc_list, stp_list, tmp_list = [], [], [], [], [], []
    t_cursor = 0.0

    p1, p2 = v_peaks

    for c in range(1, n_cycles + 1):
        knee_loss = 0.0
        if knee_start and c > knee_start:
            knee_loss = 0.00018 * ((c - knee_start) ** 1.65)
        formation_factor = 1.035 if c == 1 else 1.0
        ret = max(0.68, 1.0 - fade_per_cyc * (c - 1) - knee_loss)
        q_dchg = q0_ah * ret
        q_chg = q_dchg * (1.06 if c == 1 else 1.0035) * formation_factor
        r_cyc = r0_ohm * (1.0 + r_growth_per_cyc * (c - 1) + (0.8 * knee_loss))

        # Step 1: Rest before Charge (3 points, 30s)
        for k in range(3):
            t_list.append(t_cursor)
            v_list.append(3.05 + rng.normal(0, 0.0004))
            i_list.append(0.0)
            cyc_list.append(c)
            stp_list.append(1)
            tmp_list.append(temp_base_c + rng.normal(0, 0.08))
            t_cursor += 10.0

        # Step 2: CC Charge (soc 0 -> 1)
        chg_dur_s = (q_chg / i_chg_a) * 3600.0
        dt_chg = chg_dur_s / pts_per_half
        soc = np.linspace(0.0, 1.0, pts_per_half)
        # Inverse-sigmoid + two Gaussian plateaus -> realistic two-peak dQ/dV
        ocv_chg = (
            3.12
            + 0.92 * soc
            + 0.09 * np.tanh((soc - 0.28) / 0.08)
            + 0.08 * np.tanh((soc - 0.68) / 0.09)
            + (p1 - 3.65) * 0.35
        )
        v_chg = ocv_chg + i_chg_a * r_cyc + rng.normal(0, 0.0005, pts_per_half)
        for k in range(pts_per_half):
            t_list.append(t_cursor)
            v_list.append(float(np.clip(v_chg[k], 2.75, 4.28)))
            i_list.append(i_chg_a)
            cyc_list.append(c)
            stp_list.append(2)
            tmp_list.append(temp_base_c + 1.2 * soc[k] + rng.normal(0, 0.08))
            t_cursor += dt_chg

        # Step 3: Rest before Discharge (4 points, 40s) -> clean REST -> DCHG DCIR boundary
        v_top_ocv = float(ocv_chg[-1])
        for k in range(4):
            t_list.append(t_cursor)
            v_list.append(v_top_ocv + rng.normal(0, 0.0003))
            i_list.append(0.0)
            cyc_list.append(c)
            stp_list.append(3)
            tmp_list.append(temp_base_c + 0.6 + rng.normal(0, 0.06))
            t_cursor += 10.0

        # Step 4: CC Discharge (soc 1 -> 0)
        dchg_dur_s = (q_dchg / abs(i_dchg_a)) * 3600.0
        dt_dchg = dchg_dur_s / pts_per_half
        soc_d = np.linspace(1.0, 0.0, pts_per_half)
        ocv_dchg = (
            3.10
            + 0.92 * soc_d
            + 0.09 * np.tanh((soc_d - 0.28) / 0.08)
            + 0.08 * np.tanh((soc_d - 0.68) / 0.09)
            + (p2 - 3.65) * 0.35
        )
        # Ensure first 10s pulse drop accurately reflects r_cyc
        v_dchg = ocv_dchg - abs(i_dchg_a) * r_cyc + rng.normal(0, 0.0004, pts_per_half)
        for k in range(pts_per_half):
            # Insert a 5s pulse sample right after rest for high-precision 10s DCIR capture
            if k == 0:
                t_list.append(t_cursor)
                v_list.append(float(v_top_ocv - abs(i_dchg_a) * r_cyc * 0.92))
                i_list.append(-abs(i_dchg_a))
                cyc_list.append(c)
                stp_list.append(4)
                tmp_list.append(temp_base_c + 0.8)
                t_cursor += 5.0

            t_list.append(t_cursor)
            v_list.append(float(np.clip(v_dchg[k], 2.65, 4.25)))
            i_list.append(-abs(i_dchg_a))
            cyc_list.append(c)
            stp_list.append(4)
            tmp_list.append(temp_base_c + 1.5 * (1.0 - soc_d[k]) + rng.normal(0, 0.08))
            t_cursor += dt_dchg

    return (
        np.array(t_list, dtype=np.float64),
        np.array(v_list, dtype=np.float64),
        np.array(i_list, dtype=np.float64),
        np.array(cyc_list, dtype=np.int32),
        np.array(stp_list, dtype=np.int32),
        np.array(tmp_list, dtype=np.float64),
    )


def write_demo_cycler_files(target_dir: Path) -> list[tuple[Path, str, str]]:
    """
    Writes 4 realistic multi-cycler lab files (Maccor .txt, BioLogic .mpt with European comma-decimals,
    and canonical BDF exports representing Arbin & Neware channels) so the 1-click Live Pitch Demo
    exercises the real magic-byte detector, unit normalizer, and trapezoidal KPI/DCIR/dQ-dV engine.
    Returns list of (path, display_filename, vendor_override_or_empty).
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    created: list[tuple[Path, str, str]] = []

    # 1. Maccor (.txt) - NMC811 Baseline Pouch Cell (40 cycles, steady retention)
    t, v, i_a, cyc, stp, tmp = _synthesize_electrochem_trace(
        n_cycles=40,
        q0_ah=2.85,
        fade_per_cyc=0.0022,
        knee_start=None,
        r0_ohm=0.024,
        r_growth_per_cyc=0.0085,
        i_chg_a=1.425,
        i_dchg_a=2.85,
        v_peaks=(3.68, 3.66),
        temp_base_c=25.2,
        seed=101,
    )
    maccor_path = target_dir / "NMC811_Baseline_Ch04_Maccor.txt"
    lines = [
        "Today's Date:\t01 December 2026\tDate of Test:\t28 November 2026, 09:15:00 AM",
        "Filename:\tNMC811_Baseline_Ch04\tTester Channel:\t4",
        "Procedure:\tR&D_Aging_1C.000\tDescription:\tNMC811/SiOx Pouch",
        "Rec#\tCyc#\tStep\tTestTime\tStepTime\tAmp-hr\tWatt-hr\tAmps\tVolts\tState\tAux #1\tUnits",
    ]
    for idx in range(len(t)):
        state = "C" if i_a[idx] > 1e-5 else ("D" if i_a[idx] < -1e-5 else "R")
        sec_total = t[idx]
        days = int(sec_total // 86400)
        rem = sec_total % 86400
        hrs = int(rem // 3600)
        rem %= 3600
        mins = int(rem // 60)
        secs = rem % 60
        t_str = f"{days}d {hrs:02d}:{mins:02d}:{secs:05.2f}"
        lines.append(
            f"{idx + 1}\t{cyc[idx]}\t{stp[idx]}\t{t_str}\t0d 00:00:10.00\t0.0\t0.0\t{abs(i_a[idx]):.5f}\t{v[idx]:.5f}\t{state}\t{tmp[idx]:.2f}\tC"
        )
    maccor_path.write_bytes(("\n".join(lines) + "\n").encode("latin-1", errors="replace"))
    created.append((maccor_path, maccor_path.name, ""))

    # 2. BioLogic (.mpt) - German Locale Comma-Decimal Silicon-Dominant Cell (40 cycles, knee @ cyc 26)
    t2, v2, i2_a, cyc2, stp2, tmp2 = _synthesize_electrochem_trace(
        n_cycles=40,
        q0_ah=2.92,
        fade_per_cyc=0.0038,
        knee_start=25,
        r0_ohm=0.028,
        r_growth_per_cyc=0.016,
        i_chg_a=1.46,
        i_dchg_a=2.92,
        v_peaks=(3.71, 3.64),
        temp_base_c=35.0,
        seed=202,
    )
    mpt_path = target_dir / "SiC_HighTemp_45C_BioLogic.de.mpt"
    mpt_lines = [
        "EC-Lab ASCII FILE",
        "Nb header lines : 6",
        "",
        "Modulo Bat - High Temp Aging",
        "",
        "time/s\tEwe/V\tI/mA\tcycle number\tNs\tTemperature/°C",
    ]
    for idx in range(len(t2)):
        ts = f"{t2[idx]:.3f}".replace(".", ",")
        vs = f"{v2[idx]:.5f}".replace(".", ",")
        ims = f"{i2_a[idx] * 1000.0:.3f}".replace(".", ",")
        tmps = f"{tmp2[idx]:.2f}".replace(".", ",")
        mpt_lines.append(f"{ts}\t{vs}\t{ims}\t{cyc2[idx]}\t{stp2[idx]}\t{tmps}")
    mpt_path.write_bytes(("\n".join(mpt_lines) + "\n").encode("latin-1", errors="replace"))
    created.append((mpt_path, mpt_path.name, ""))

    # 3. Electrolyte Additive 'B2' Cell (Arbin Channel simulation via canonical BDF, badged ARBIN_RES)
    t3, v3, i3_a, cyc3, stp3, tmp3 = _synthesize_electrochem_trace(
        n_cycles=40,
        q0_ah=2.88,
        fade_per_cyc=0.0011,
        knee_start=None,
        r0_ohm=0.021,
        r_growth_per_cyc=0.0042,
        i_chg_a=1.44,
        i_dchg_a=2.88,
        v_peaks=(3.67, 3.66),
        temp_base_c=25.0,
        seed=303,
    )
    arbin_sim_path = target_dir / "20261128_AdditiveB2_Ch12_Arbin.parquet"
    pl.DataFrame(
        {
            "Test Time / s": t3,
            "Voltage / V": v3,
            "Current / A": i3_a,
            "Cycle Count": cyc3,
            "Step Count": stp3,
            "Ambient Temperature / degC": tmp3,
        }
    ).write_parquet(arbin_sim_path)
    created.append((arbin_sim_path, "20261128_AdditiveB2_Ch12.res", "ARBIN_RES"))

    # 4. Fast-Charge 2C Stress Cell (Neware BTS85 simulation via canonical BDF, badged NEWARE_NDAX)
    t4, v4, i4_a, cyc4, stp4, tmp4 = _synthesize_electrochem_trace(
        n_cycles=40,
        q0_ah=2.80,
        fade_per_cyc=0.0031,
        knee_start=30,
        r0_ohm=0.026,
        r_growth_per_cyc=0.0125,
        i_chg_a=2.80,
        i_dchg_a=2.80,
        v_peaks=(3.70, 3.63),
        temp_base_c=31.5,
        seed=404,
    )
    neware_sim_path = target_dir / "BTS85_2C_FastChg_Unit09_Neware.parquet"
    pl.DataFrame(
        {
            "Test Time / s": t4,
            "Voltage / V": v4,
            "Current / A": i4_a,
            "Cycle Count": cyc4,
            "Step Count": stp4,
            "Ambient Temperature / degC": tmp4,
        }
    ).write_parquet(neware_sim_path)
    created.append((neware_sim_path, "BTS85-2C-FastChg-Unit09.ndax", "NEWARE_NDAX"))

    return created
