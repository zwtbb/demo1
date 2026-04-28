from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def pipeline_ready() -> None:
    completed = subprocess.run([sys.executable, "run_all.py", "--mode", "synthetic"], cwd=ROOT)
    assert completed.returncode == 0
