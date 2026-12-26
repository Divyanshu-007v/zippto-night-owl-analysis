"""Execute the @T blocks in sql/04_unit_economics_tables.sql and export CSVs."""
import re
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "data" / "outputs"
DB = OUTPUTS / "zippto.duckdb"

con = duckdb.connect(str(DB), read_only=True)
text = (ROOT / "sql" / "04_unit_economics_tables.sql").read_text(encoding="utf-8")
for block in re.split(r"^-- @T", text, flags=re.M)[1:]:
    header, _, body = block.partition("\n")
    number, _, title = header.partition(" | ")
    df = con.execute(body.strip()).fetchdf()
    output = OUTPUTS / f"ue_T{number}.csv"
    df.to_csv(output, index=False)
    print(f"T{number}: {title.strip()} -> {output.name}")
con.close()
