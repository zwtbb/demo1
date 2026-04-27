from __future__ import annotations

import re
from pathlib import Path

import duckdb


ROOT = Path(__file__).resolve().parents[1]
MART_DIR = ROOT / "data" / "mart"
DB_PATH = MART_DIR / "ai_qna.duckdb"
METRIC_SQL = ROOT / "sql" / "02_metric_queries.sql"


def read_named_queries(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(r"--\s*name:\s*(?P<name>[a-zA-Z0-9_]+)\s*\n(?P<sql>.*?)(?=\n--\s*name:|\Z)", re.S)
    queries = {}
    for match in pattern.finditer(text):
        name = match.group("name")
        sql = match.group("sql").strip().rstrip(";")
        if sql:
            queries[name] = sql
    return queries


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Missing DuckDB database. Run scripts/load_to_duckdb.py first: {DB_PATH}")
    queries = read_named_queries(METRIC_SQL)
    if not queries:
        raise ValueError(f"No named queries found in {METRIC_SQL}")

    MART_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB_PATH))
    for name, sql in queries.items():
        frame = con.execute(sql).fetchdf()
        output_path = MART_DIR / f"{name}.csv"
        frame.to_csv(output_path, index=False, encoding="utf-8")
        print(f"Wrote {output_path}: {len(frame):,} rows")
    con.close()


if __name__ == "__main__":
    main()
