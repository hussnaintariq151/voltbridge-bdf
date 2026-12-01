from __future__ import annotations

import sys
from pathlib import Path

# Add apps/backend to sys.path so `src.*` imports resolve cleanly on Vercel Serverless
BACKEND_ROOT = Path(__file__).resolve().parent.parent / "apps" / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from src.main import app  # noqa: E402, F401
