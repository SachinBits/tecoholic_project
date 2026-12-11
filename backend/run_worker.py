"""Entry point for the siteguard-worker container: python backend/run_worker.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.worker import main  # noqa: E402

main()
