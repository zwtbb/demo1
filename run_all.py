from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "config.yaml"
MART_DIR = ROOT / "data" / "mart"


def run_step(name: str, args: list[str]) -> None:
    print(f"\n==> START {name}")
    completed = subprocess.run([sys.executable, *args], cwd=ROOT)
    if completed.returncode != 0:
        print(f"==> FAILED {name}: {completed.returncode}")
        raise SystemExit(completed.returncode)
    print(f"==> END {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the AI Product Analytics & RAG Evaluation Workbench pipeline.")
    parser.add_argument("--mode", choices=["realdata", "synthetic"], default="realdata")
    parser.add_argument("--enable-llm-generation", action="store_true")
    parser.add_argument("--sample-limit", type=int, default=100)
    args = parser.parse_args()
    if args.mode == "synthetic":
        parser.error(
            "synthetic baseline has been removed; this repository now only supports the real-data RAG evaluation workbench."
        )

    config_arg = str(CONFIG_PATH)
    steps = [
        ("ingest_datasets", ["scripts/ingest_datasets.py", "--config", config_arg]),
        ("run_rag_experiments", ["scripts/run_rag_experiments.py", "--config", config_arg]),
        ("run_evaluators", ["scripts/run_evaluators.py", "--config", config_arg]),
        ("tag_badcases", ["scripts/tag_badcases.py", "--config", config_arg]),
        ("build_metrics", ["scripts/build_metrics.py", "--config", config_arg]),
    ]
    if args.enable_llm_generation:
        steps.append(
            (
                "run_optional_generation",
                [
                    "scripts/run_optional_generation.py",
                    "--config",
                    config_arg,
                    "--sample-limit",
                    str(args.sample_limit),
                ],
            )
        )
    validate_args = ["scripts/validate_outputs.py", "--config", config_arg]
    if args.enable_llm_generation:
        validate_args.append("--require-optional-generation")
    steps.extend(
        [
            ("append_eval_run_registry", ["scripts/append_eval_run_registry.py", "--config", config_arg]),
            ("export_assets", ["scripts/export_assets.py"]),
            ("validate_outputs", validate_args),
        ]
    )

    for name, step_args in steps:
        run_step(name, step_args)

    print("\nArtifact summary:")
    for path in sorted(MART_DIR.glob("*")):
        if path.is_file():
            print(f"- {path}: {path.stat().st_size:,} bytes")
    print("\nReal-data RAG evaluation workbench pipeline completed.")


if __name__ == "__main__":
    main()
