# Architecture & Lab-Core Pipeline

## Design Philosophy ("10-Second R&D Pitch")

Battery test labs operate heterogeneous cycler fleets (**Arbin `.res`**, **Neware `.nda/.ndax`**, **BioLogic `.mpr/.mpt`**, **Maccor `.txt`**). Vendor summary tables disagree on sign conventions, step boundaries, locale decimal separators, and pulse DCIR definitions.

VoltBridge wraps a **10% Vendor Adapter + 90% Deterministic Canonical Engine** inside a thin React + FastAPI workbench:

```mermaid
flowchart LR
    A["Drag & Drop Mixed Files\n(.res, .nda, .ndax, .mpr, .mpt, .txt)"] --> B["Magic-Byte Detector\n(detect_vendor)"]
    B --> C["10% Vendor Adapters\nSI Units (s, V, A, degC) + Time Repair"]
    C --> D["Canonical Polars Frame\n& Zstd Parquet Cache"]
    D --> E["90% Deterministic Core Engine\nTrapezoidal KPIs · Pulse DCIR · Savitzky-Golay dQ/dV"]
    E --> F["Instant Interactive Plotly UI\n+ One-Click BDF Parquet / CSV / JSON Export"]
```

## Key Scientific Guarantees

1. **Zero Extension Trust**: `detect_vendor` inspects magic bytes (`BIO-LOGIC MODULAR FILE`, `NEWARE`, `PK\x03\x04` + `.ndc`/`step.xml`, `Standard Jet/ACE DB`, Maccor signatures). Spoofed files are rejected automatically.
2. **Strict SI & Monotonic Time**:
   - Milliamps/microamps and millivolts are scaled to strict SI `Amperes (A)` (`CHG > 0`, `DCHG < 0`) and `Volts (V)`.
   - European comma-decimals (`3,412E+00`) in German/French BioLogic `.mpt` and Maccor `.txt` exports are auto-detected.
   - Step-time resets (Neware) and checkpoint negative `dt` jumps (Arbin) are deterministically stitched/repaired.
   - Arbin `.res` files use `mdbtools` when available (Linux/Docker) and fall back automatically to pure-Python `access-parser` on Windows.
3. **Vendor-Summary-Free Analytics**:
   - **Capacity Retention & CE**: Computed via within-step trapezoidal integration of `I(t)` and `V(t)·I(t)`.
   - **Pulse DCIR**: Extracted at `REST -> CHG/DCHG` boundaries within configurable `Δt` pulse windows (`1s`, `5s`, `10s`, `30s`).
   - **Differential Capacity (`dQ/dV`)**: Computed on a uniform `5 mV` voltage grid with Savitzky-Golay smoothing (`polyorder=2`).
