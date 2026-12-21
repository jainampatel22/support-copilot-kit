"""Vercel entrypoint for the API project (support-copilot-kit-api). The app lives in api/copilot."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "api"))

from copilot.app import app  # noqa: E402,F401
