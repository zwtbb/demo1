from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[2]
V2_ROOT = ROOT / "v2_realdata"
CONFIG_PATH = V2_ROOT / "config.yaml"
RAW_DIR = V2_ROOT / "data" / "raw"
PROCESSED_DIR = V2_ROOT / "data" / "processed"
MART_DIR = V2_ROOT / "data" / "mart"


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    config_path = Path(path) if path else CONFIG_PATH
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def db_path(config: dict[str, Any]) -> Path:
    return ROOT / config["duckdb_path"]


def ensure_dirs() -> None:
    for directory in [RAW_DIR, PROCESSED_DIR, MART_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
