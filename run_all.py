from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd

from scripts.config_utils import load_config


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.yaml"
MART_DIR = ROOT / "data" / "mart"


def run_step(name: str, args: list[str]) -> None:
    print(f"\n==> START {name}")
    completed = subprocess.run([sys.executable, *args], cwd=ROOT)
    if completed.returncode != 0:
        print(f"==> FAILED {name} with exit code {completed.returncode}")
        raise SystemExit(completed.returncode)
    print(f"==> END {name}")


def print_summary() -> None:
    outputs = [
        "overall_metrics.csv",
        "intent_metrics.csv",
        "badcase_distribution.csv",
        "ab_query_metrics.csv",
        "ab_user_metrics.csv",
        "ab_guardrail_metrics.csv",
        "badcase_examples.csv",
        "ab_summary.json",
    ]
    print("\nArtifact summary:")
    for filename in outputs:
        path = MART_DIR / filename
        if path.exists():
            if path.suffix == ".csv":
                rows = len(pd.read_csv(path))
                print(f"- {path}: {rows:,} rows")
            else:
                print(f"- {path}: {path.stat().st_size:,} bytes")
        else:
            print(f"- {path}: missing")


def main() -> None:
    config = load_config(CONFIG_PATH)
    seed = str(config["random_seed"])
    query_count = str(config["query_count"])
    user_count = str(config["user_count"])
    config_arg = str(CONFIG_PATH)

    steps = [
        ("generate_data", ["scripts/generate_data.py", "--config", config_arg, "--seed", seed, "--queries", query_count, "--users", user_count]),
        ("load_to_duckdb", ["scripts/load_to_duckdb.py"]),
        ("tag_badcases", ["scripts/tag_badcases.py", "--config", config_arg]),
        ("build_metrics", ["scripts/build_metrics.py"]),
        ("run_ab_test", ["scripts/run_ab_test.py", "--config", config_arg]),
        ("validate_outputs", ["scripts/validate_outputs.py"]),
        ("export_assets", ["scripts/export_assets.py"]),
    ]
    for name, args in steps:
        run_step(name, args)
    print_summary()
    print("\nPipeline completed successfully.")


if __name__ == "__main__":
    main()
