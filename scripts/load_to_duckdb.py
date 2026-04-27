from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
MART_DIR = ROOT / "data" / "mart"
DB_PATH = MART_DIR / "ai_qna.duckdb"
CREATE_TABLES_SQL = ROOT / "sql" / "01_create_tables.sql"

TABLE_FILES = {
    "dim_user": "dim_user.csv",
    "fact_query": "fact_query.csv",
    "fact_retrieval": "fact_retrieval.csv",
    "fact_answer": "fact_answer.csv",
    "fact_feedback": "fact_feedback.csv",
    "fact_experiment_assignment": "fact_experiment_assignment.csv",
}

DATE_COLUMNS = {
    "dim_user": ["register_date"],
    "fact_query": ["query_time"],
    "fact_experiment_assignment": ["assign_time"],
}


def read_table_csv(table: str, filename: str) -> pd.DataFrame:
    path = RAW_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Missing input CSV: {path}")
    return pd.read_csv(path, parse_dates=DATE_COLUMNS.get(table, []))


def main() -> None:
    MART_DIR.mkdir(parents=True, exist_ok=True)
    if not CREATE_TABLES_SQL.exists():
        raise FileNotFoundError(f"Missing SQL file: {CREATE_TABLES_SQL}")

    con = duckdb.connect(str(DB_PATH))
    con.execute(CREATE_TABLES_SQL.read_text(encoding="utf-8"))

    for table, filename in TABLE_FILES.items():
        frame = read_table_csv(table, filename)
        con.execute(f"DELETE FROM {table}")
        con.register("loaded_frame", frame)
        con.execute(f"INSERT INTO {table} SELECT * FROM loaded_frame")
        con.unregister("loaded_frame")
        count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"Loaded {table}: {count:,} rows")

    con.close()
    print(f"DuckDB database ready: {DB_PATH}")


if __name__ == "__main__":
    main()
