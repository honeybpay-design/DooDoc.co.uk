"""Backwards-compatible ASGI entrypoint (`uvicorn backend.api:app`)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure workspace root is on sys.path for `integrations` & `backend` imports
ROOT = str(Path(__file__).resolve().parent.parent)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.app.main import app, create_app  # noqa: E402, F401

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
