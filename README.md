---
title: VoltBridge BDF Cycler API
emoji: ⚡
colorFrom: blue
colorTo: green
sdk: docker
app_port: 7860
pinned: false
---

# VoltBridge BDF — 10-Second Multi-Cycler Battery Analytics Workbench

A thin, R&D-ready **React + FastAPI** monorepo that turns raw mixed-vendor battery cycler files (**Arbin**, **Neware**, **BioLogic**, **Maccor**) into harmonized **Battery Data Format (BDF)** datasets and interactive electrochemical diagnostics in seconds.

## Core Capabilities

1. **Multi-Vendor Drag-and-Drop Upload**: Drop 3–4+ mixed cycler files simultaneously (`.res`, `.nda`, `.ndax`, `.mpr`, `.mpt`, `.txt`) — plus a **1-click 4-Vendor Live Demo Batch** for instant live pitches.
2. **Instant Interactive Plots (Plotly)**:
   - **Capacity Retention & Fade** (`Retention %` with `80% EoL` threshold, `Discharge Capacity mAh`, `Coulombic Efficiency %`)
   - **DCIR Growth** (`REST -> DCHG / CHG` transition extraction with live `1s / 5s / 10s / 30s` pulse window switching)
   - **Differential Capacity (`dQ/dV`) Evolution** (`5 mV` uniform grid + Savitzky-Golay smoothing across early/mid/late or custom cycles)
3. **One-Click Export**: Download clean **Official BDF Parquet**, **Official BDF CSV**, and **JSON R&D Summary** for the entire batch or individual cells.

---

## Monorepo Structure

```text
Prototype/
├── apps/
│   ├── backend/                 # FastAPI + Polars + SciPy Cycler Engine
│   │   ├── src/
│   │   │   ├── config/          # Environment & shared BDF spec loader
│   │   │   ├── routes/          # /api/v1/batches & /health routers
│   │   │   ├── controllers/     # Upload, demo, DCIR, dQ/dV & export handlers
│   │   │   ├── services/        # Magic-byte detector, 4 vendor adapters, KPI/DCIR/dQ-dV engine
│   │   │   ├── models/          # Pydantic v2 response & request schemas
│   │   │   ├── middlewares/     # CORS, X-Process-Time-Ms header, error handlers
│   │   │   └── main.py          # FastAPI entrypoint
│   │   ├── tests/               # Pytest suite (detector, spoof guards, KPIs, API exports)
│   │   ├── requirements.txt
│   │   ├── Dockerfile
│   │   └── package.json
│   │
│   └── frontend/                # React 18 + Vite + Plotly Workbench
│       ├── public/
│       ├── src/
│       │   ├── components/      # DropzonePanel, ExportBar, CellRosterStrip, Capacity/DCIR/dQ-dV Plots
│       │   ├── pages/           # WorkbenchPage
│       │   ├── services/        # FastAPI client & blob export downloader
│       │   ├── hooks/           # useBatchWorkbench state & cache hook
│       │   ├── assets/
│       │   └── App.jsx
│       ├── Dockerfile
│       └── package.json
│
├── packages/                    # Shared cross-stack contracts
│   ├── constants/               # Shared bdf_spec.json (BDF column map, vendor signatures, defaults)
│   ├── shared-types/            # TypeScript interfaces & enum constants
│   └── validation/              # Common Zod schemas & client file validator
│
├── docs/
│   └── architecture.md
├── docker-compose.yml
├── package.json                 # Root npm workspaces
└── README.md
```

---

## Quick Start

### Option A: Local Development (Windows / macOS / Linux)

1. **Install Python backend dependencies**:
   ```bash
   cd apps/backend
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   # source .venv/bin/activate
   pip install -r requirements.txt
   ```
   *(Note: On Windows, Arbin `.res` files work out-of-the-box via pure-Python `access-parser`; on Linux/Docker, `mdbtools` is used automatically when installed.)*

2. **Install Node workspace dependencies (from monorepo root)**:
   ```bash
   cd ../..
   npm install
   ```

3. **Start Backend + Frontend together**:
   ```bash
   npm run dev
   ```
   - **Frontend UI**: http://localhost:5173
   - **FastAPI Docs (Swagger)**: http://localhost:8000/docs

### Option B: Docker Compose (Includes `mdbtools` + Nginx)

```bash
docker compose up --build
```
Then open **http://localhost:5173**.

---

## Running Backend Tests

```bash
cd apps/backend
pytest tests -v
```
