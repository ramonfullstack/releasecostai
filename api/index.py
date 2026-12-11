"""Vercel serverless entrypoint for the FastAPI app.

The app package lives in `apps/api`; Vercel runs from the repo root, so add it
to sys.path before importing. Not verified on Vercel yet (no deploy credentials);
the container image in apps/api/Dockerfile is the tested deployment path.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))

from app.main import app  # noqa: E402

__all__ = ["app"]
