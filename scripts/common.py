from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config.yaml"
RAW_DIR = ROOT / "data" / "raw_events"
PROCESSED_DIR = ROOT / "data" / "processed"
MART_DIR = ROOT / "data" / "mart"


def load_config(path: str | Path | None = None) -> dict[str, Any]:
    config_path = Path(path) if path else CONFIG_PATH
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def db_path(config: dict[str, Any]) -> Path:
    return ROOT / config["duckdb_path"]


def ensure_dirs() -> None:
    for directory in [RAW_DIR, PROCESSED_DIR, MART_DIR]:
        directory.mkdir(parents=True, exist_ok=True)
