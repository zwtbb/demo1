from __future__ import annotations

from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "v2_realdata" / "data" / "mart" / "rag_eval_workbench.duckdb"


def test_ingested_dataset_counts() -> None:
    con = duckdb.connect(str(DB))
    counts = dict(con.execute("SELECT dataset_source, COUNT(*) FROM dim_dataset_sample GROUP BY 1").fetchall())
    con.close()
    assert counts["dureader"] >= 1000
    assert counts["ragtruth"] >= 1000
