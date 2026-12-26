# Zippto SQL analysis

These four DuckDB SQL files are adapted from the teammate's SQL implementation and are intended to reproduce the cleaned analysis from the raw dataset.

## Run order

From the repository root in the VS Code terminal:

```bash
pip install duckdb pandas
python src/run_sql.py 01_clean.sql 02_unit_economics.sql
python src/answers.py
python src/tables.py
```

By default, the scripts read CSVs from `data/raw/` and write the DuckDB database and exports to `data/outputs/`. If your raw files are elsewhere, set `ZIPPTO_DATA` to that folder before running `src/run_sql.py`.

PowerShell example if needed:

```powershell
$env:ZIPPTO_DATA = "data/raw"
python src/run_sql.py 01_clean.sql 02_unit_economics.sql
```

## What each SQL file does

- `01_clean.sql`: reads the raw CSVs, converts UTC timestamps to IST, standardizes city labels, removes duplicate/test rows, links refund rows to their original delivered orders, and creates `orders_clean` plus `clean_log`.
- `02_unit_economics.sql`: builds store-night costs and order-level contribution margin, including fixed night-store costs.
- `03_questions.sql`: contains the 12 business-question queries.
- `04_unit_economics_tables.sql`: builds the hour-band, city, weekly and break-even unit-economics tables.

## Reconciliation notes

- Night means order placement from 00:00 through 03:59 IST. The launch cutoff is 2026-09-28 00:00 IST.
- Refund rows use an `-R` order-ID suffix and are linked to the original delivered order. Launch and night/day classification come from the original order timestamp, not the refund timestamp.
- The unit-economics calculation follows the cost sheet: `0.22 * (GMV - discount) + delivery_fee - rider_cost - packaging - allocated night-store cost`.
- The experiment's causal margin comparison must use variable contribution margin before shared fixed store costs. The SQL Q12 query only answers order frequency per assigned user; use the separate experiment analysis for statistical inference and treatment profitability.
- The fixed night-store period is 2026-09-28 through 2026-11-22 inclusive: 56 nights, 16 night-enabled stores, 896 store-nights, and ₹20,60,800 total fixed cost.
- The SQL clean log uses different units for some audit rows (e.g. distinct city labels before/after), so interpret its `rows_before`/`rows_after` fields alongside each issue's description rather than assuming every row is an order count.

## Current validation status

The independent pandas verifier from the teammate's bundle reproduced 23/23 comparisons against the bundle's pre-generated SQL answer outputs using the uploaded raw dataset. The SQL itself still needs to be executed locally with DuckDB installed; do not treat the pre-generated-output comparison as a fresh SQL execution.
