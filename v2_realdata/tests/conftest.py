from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="session", autouse=True)
def v2_pipeline_ready() -> None:
    completed = subprocess.run([sys.executable, "run_all.py", "--mode", "realdata"], cwd=ROOT)
    assert completed.returncode == 0
