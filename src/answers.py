"""Execute the @Q blocks in sql/03_questions.sql and export answer results."""
import json
import re
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "data" / "outputs"
DB = OUTPUTS / "zippto.duckdb"

con = duckdb.connect(str(DB), read_only=True)
text = (ROOT / "sql" / "03_questions.sql").read_text(encoding="utf-8")
blocks = re.split(r"^-- @Q", text, flags=re.M)[1:]
results = []
for block in blocks:
    header, _, body = block.partition("\n")
    number, _, title = header.partition(" | ")
    sql = body.strip()
    df = con.execute(sql).fetchdf()
    results.append({"q": int(number), "title": title.strip(), "sql": sql,
                    "rows": json.loads(df.to_json(orient="records"))})
    print(f"Q{number}: {title.strip()}\n{df.to_string(index=False)}\n")

(OUTPUTS / "answers.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
con.execute("SELECT * FROM clean_log ORDER BY step").fetchdf().to_csv(
    OUTPUTS / "clean_log_sql.csv", index=False
)
con.close()
print(f"Saved answer outputs in {OUTPUTS}")
