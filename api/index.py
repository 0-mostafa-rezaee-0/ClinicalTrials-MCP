"""Vercel entry point: serves the FastAPI web app (src/trials_mcp/web.py) as one Python function.

Vercel finds `app` here. Locally you keep using `uvicorn trials_mcp.web:app` after `pip install -e .`.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trials_mcp.web import app  # noqa: E402,F401
