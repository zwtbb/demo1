from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from scripts.common import CONFIG_PATH, MART_DIR, ROOT


def run_step(name: str, args: list[str]) -> None:
    print(f"\n==> START v2 {name}")
    completed = subprocess.run([sys.executable, *args], cwd=ROOT)
    if completed.returncode != 0:
        print(f"==> FAILED v2 {name}: {completed.returncode}")
        raise SystemExit(completed.returncode)
    print(f"==> END v2 {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run v2 real-data workbench pipeline.")
    parser.add_argument("--enable-llm-generation", action="store_true")
    parser.add_argument("--sample-limit", type=int, default=100)
    args = parser.parse_args()
    config_arg = str(CONFIG_PATH)
    steps = [
        ("ingest_datasets", ["v2_realdata/scripts/ingest_datasets.py", "--config", config_arg]),
        ("run_rag_experiments", ["v2_realdata/scripts/run_rag_experiments.py", "--config", config_arg]),
        ("run_evaluators", ["v2_realdata/scripts/run_evaluators.py", "--config", config_arg]),
        ("tag_badcases", ["v2_realdata/scripts/tag_badcases.py", "--config", config_arg]),
        ("build_metrics", ["v2_realdata/scripts/build_metrics.py", "--config", config_arg]),
    ]
    if args.enable_llm_generation:
        steps.append(
            (
                "run_optional_generation",
                [
                    "v2_realdata/scripts/run_optional_generation.py",
                    "--config",
                    config_arg,
                    "--sample-limit",
                    str(args.sample_limit),
                ],
            )
        )
    validate_args = ["v2_realdata/scripts/validate_outputs.py", "--config", config_arg]
    if args.enable_llm_generation:
        validate_args.append("--require-optional-generation")
    steps.extend(
        [
        ("append_eval_run_registry", ["v2_realdata/scripts/append_eval_run_registry.py", "--config", config_arg]),
        ("validate_outputs", validate_args),
        ("export_assets", ["v2_realdata/scripts/export_assets.py"]),
        ]
    )
    for name, args in steps:
        run_step(name, args)
    print("\nV2 artifact summary:")
    for path in sorted(MART_DIR.glob("*")):
        if path.is_file():
            print(f"- {path}: {path.stat().st_size:,} bytes")
    print("\nV2 real-data workbench pipeline completed.")


if __name__ == "__main__":
    main()
