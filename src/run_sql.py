"""Run the Zippto DuckDB SQL pipeline from the project root.

Usage (from project root):
    python src/run_sql.py 01_clean.sql 02_unit_economics.sql

By default, raw CSV files are read from data/raw and the database is written
under data/outputs. Override the raw folder with ZIPPTO_DATA if needed.
"""
import os
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("ZIPPTO_DATA", ROOT / "data" / "raw")).resolve()
OUTPUTS = ROOT / "data" / "outputs"
OUTPUTS.mkdir(parents=True, exist_ok=True)
DB = OUTPUTS / "zippto.duckdb"


def run(files):
    con = duckdb.connect(str(DB))
    for filename in files:
        sql_path = ROOT / "sql" / filename
        if not sql_path.exists():
            raise FileNotFoundError(f"SQL file not found: {sql_path}")
        sql = sql_path.read_text(encoding="utf-8")
        sql = sql.replace("$DATA", DATA.as_posix()).replace("$OUT", OUTPUTS.as_posix())
        con.execute(sql)
        print(f"Ran {filename}")
    return con


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Usage: python src/run_sql.py 01_clean.sql 02_unit_economics.sql")
    con = run(sys.argv[1:])
    print(f"Database ready: {DB}")
    con.close()
