from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "v2_realdata" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from run_evaluators import parse_ragtruth_label  # noqa: E402


def test_ragtruth_json_negative_label_is_not_hallucination() -> None:
    parsed = parse_ragtruth_label('{"evident_conflict": 0, "baseless_info": 0}')
    assert parsed["hallucination_flag"] is False
    assert parsed["hallucination_type"] == "none"
    assert parsed["parse_status"] == "parsed_json"


def test_ragtruth_json_conflict_priority() -> None:
    parsed = parse_ragtruth_label('{"evident_conflict": 1, "baseless_info": 1}')
    assert parsed["hallucination_flag"] is True
    assert parsed["hallucination_type"] == "conflict"


def test_ragtruth_json_baseless_label() -> None:
    parsed = parse_ragtruth_label('{"evident_conflict": 0, "baseless_info": 1}')
    assert parsed["hallucination_flag"] is True
    assert parsed["hallucination_type"] == "baseless"
