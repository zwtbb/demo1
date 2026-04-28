from __future__ import annotations

from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "v2_realdata" / "data" / "mart" / "rag_eval_workbench.duckdb"


def test_raw_events_schema() -> None:
    con = duckdb.connect(str(DB))
    columns = {row[1] for row in con.execute("PRAGMA table_info('raw_events')").fetchall()}
    count = con.execute("SELECT COUNT(*) FROM raw_events").fetchone()[0]
    event_types = {row[0] for row in con.execute("SELECT DISTINCT event_type FROM raw_events").fetchall()}
    con.close()
    required = {
        "event_id",
        "event_type",
        "timestamp",
        "session_id",
        "query_id",
        "sample_id",
        "dataset_source",
        "experiment_group",
        "metadata_json",
    }
    assert required.issubset(columns)
    assert count > 0
    assert {"session_start", "query_submit", "retrieval_done", "answer_returned", "evaluator_done", "session_end"}.issubset(event_types)
