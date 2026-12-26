# Zippto Night Owl: does midnight-to-4 AM delivery pay?

Data Analyst (Build) submission. Night orders lose **₹21.52 each** (day orders earn ₹97.17), a **₹6.32 lakh** loss in the 8 weeks since launch.
Free night delivery lifted night orders per user by **14.9%**, but the lift fell from +37% (week 9) to about 0% (week 16) and cost **₹12.48 of margin per assigned user**.
Recommendation: end free delivery, keep nights in Bengaluru and Mumbai, pilot 2 night stores (not 4) in Gurugram and Hyderabad.

| Deliverable | Where |
|---|---|
| Report (M1 data quality, M2 unit economics, M3 answer table, M4 experiment, M7 AI judgment, bonus) | `docs/` (export of the report doc) and the report link below |
| CFO memo (M6, 1 page) | `docs/` and the memo link below |
| Dashboard (M5) | `dashboard/index.html` (static, opens from any web server) and `dashboard/streamlit_app.py` (Streamlit) |
| SQL | `sql/` |
| Python | `src/` |
| All outputs (answers, tables, experiment, forecast) | `outputs/` |

Links: report ______ · CFO memo ______ · live dashboard ______ (fill in after publishing)

## Reproduce everything

```bash
pip install -r requirements.txt
# unzip the dataset into ./data  (orders.csv, customers.csv, stores.csv, ...)
ZIPPTO_DATA=data python src/run_all.py      # ~40 s: clean -> margin -> answers -> experiment -> bonus -> dashboard data -> independent check
node src/test_dashboard_calc.js             # dashboard maths reproduces the SQL answers
streamlit run dashboard/streamlit_app.py    # or: cd dashboard && python -m http.server  (static dashboard)
```

`run_all.py` ends with `verify_independent.py`, a pandas-only recomputation of the 12 answers that shares no SQL with the pipeline: 23 of 23 checks agree.

## Layout

```
sql/01_clean.sql                 raw -> orders_clean, refunds, removed_duplicates, clean_log (every issue, rows affected, fix)
sql/02_unit_economics.sql        store-night costs, order_margin (net revenue, rider, packaging, store cost, contribution margin)
sql/03_questions.sql             the 12 business questions, one query each
sql/04_unit_economics_tables.sql margin by hour band, city, week; break-even volume; free-vs-control margin
src/experiment.py                randomisation checks, conversion/frequency/AOV/margin with CIs, novelty (weekly lift, trend)
src/extras.py                    bonus: night->day halo, cohort retention, capacity check, scenarios, 4-week forecast
src/export_dashboard.py          writes dashboard/cube.json and repeat.json
dashboard/                       index.html + app.js + calc.js (static) and streamlit_app.py
outputs/                         answers.json, ue_T*.csv, experiment.json, exp_weekly.csv, extras.json, scenarios.csv, ...
```

## Cleaning decisions (details in `outputs` -> `clean_log` and the report, section 1)

| Issue | Rows | Fix |
|---|---|---|
| UTC timestamps (`Z` suffix, all `legacy_pos`) | 102,224 | +05:30 to IST; matters for the midnight window |
| City spellings | 102,359 (13 spellings) | trim, lower-case, alias map to 4 cities |
| Duplicates (same `order_id` + status) | 3,702 | keep one; 1,547 are app-vs-POS pairs only visible after the IST fix |
| Test orders | 900 (917 raw) | dropped |
| Cancelled | 8,661 | excluded (not delivered) |
| Refund rows (`<id>-R`, negative GMV) | 10,005 | linked to the order; night/day and launch cut-off come from the **order**, because refund rows are stamped 6 hours later |

Result: 340,249 raw rows -> 316,981 cleaned delivered orders.

## Definitions

Night = order placed 00:00 to 03:59 IST. Since launch = on or after 28 Sep 2026 00:00 IST (week 9; 56 nights to 22 Nov).
Contribution margin per order = 22% x (GMV - discount) + delivery fee - rider cost for the order's hour - 7 packaging - night store cost (2,300 per night-enabled store per night, spread over the store-night's orders; empty store-nights would be charged too, none occurred).
Refunds are attributed to the original order. The cost sheet's margin does not deduct refunds; a stress view that does is in the report.

## Honest limits

- Scenario figures in the memo scale the control group to all customers and assume consolidated stores keep their demand. They carry no confidence interval.
- Eight weeks, two fee levels (0 and 25), no multiplicity correction on weekly and city detail.
- The "ask the data" chat bonus is not built.


## Interactive dashboard (M5)

Run the SQL pipeline and export dashboard aggregates, then launch Streamlit:

```bash
python src/run_sql.py 01_clean.sql 02_unit_economics.sql
python src/answers.py
python src/tables.py
python src/export_dashboard.py
streamlit run dashboard/streamlit_app.py
```

The dashboard uses aggregate repeat-rate slices; it does not publish customer IDs or customer-grain repeat records.
