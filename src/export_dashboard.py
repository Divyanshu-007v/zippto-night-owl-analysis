"""Export the compact data the dashboard reads: a cube (week x store x hour x group) and a customer-grain repeat table."""
import json, pathlib, duckdb, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
con = duckdb.connect(
    str(ROOT / "data" / "outputs" / "zippto.duckdb"),
    read_only=True
)
D = ROOT / "dashboard"

stores = con.execute("select store_id, city, night_enabled from stores order by store_id").fetchdf()
sidx = {s: i for i, s in enumerate(stores.store_id)}
cities = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]
groups = ["control", "free_delivery"]

cube = con.execute("""
select week_no wk, store_id, hr, exp_group g,
  count(*) n, round(sum(gmv),2) gmv, round(sum(discount),2) disc, round(sum(delivery_fee),2) fee,
  round(sum(net_revenue),2) nr, round(sum(rider_cost),2) rider, round(sum(store_cost_alloc + empty_night_alloc),2) store,
  round(sum(refund_gmv),2) refund, sum(on_time::int) ontime
from order_margin group by all order by 1,2,3,4""").fetchdf()
cube['st'] = cube.store_id.map(sidx); cube['g'] = cube.g.map({k: i for i, k in enumerate(groups)})
cols = ['wk', 'st', 'hr', 'g', 'n', 'gmv', 'disc', 'fee', 'nr', 'rider', 'store', 'refund', 'ontime']
rows = cube[cols].values.tolist()
rows = [[int(r[0]), int(r[1]), int(r[2]), int(r[3]), int(r[4])] + [round(float(x), 2) for x in r[5:12]] + [int(r[12])] for r in rows]

users = con.execute("select c.city, e.experiment_group g, count(*) n from experiment_assignment e join customers c using(customer_id) group by all").fetchdf()
users_arr = [[int(users[(users.city == c) & (users.g == g)].n.iloc[0]) for g in groups] for c in cities]

meta = dict(cities=cities, groups=groups, cols=cols,
            stores=[dict(id=r.store_id, city=r.city, night=bool(r.night_enabled)) for r in stores.itertuples()],
            assigned_users=users_arr, launch_week=9, weeks=16, packaging=7.0)
(D / "cube.json").write_text(json.dumps(dict(meta=meta, rows=rows), separators=(',', ':')))

# Privacy-preserving repeat-rate lookup: publish only aggregate counts, not customer-grain rows.
import numpy as np
cu = con.execute("""
select c.city, e.experiment_group g from experiment_assignment e join customers c using(customer_id) order by e.customer_id
""").fetchdf()
cidx = {i: i for i in range(len(cu))}
rec = con.execute("""
select e.customer_id, week_no wk,
  case when hr < 4 then 0 when hr < 11 then 1 when hr < 16 then 2 when hr < 22 then 3 else 4 end band, count(*) n
from orders_clean o join experiment_assignment e using(customer_id)
group by all order by e.customer_id, week_no, band
""").fetchdf()
customer_index = {cid: i for i, cid in enumerate(con.execute("select customer_id from experiment_assignment order by customer_id").fetchdf().customer_id)}
rec["c"] = rec.customer_id.map(customer_index)
mat = np.zeros((len(cu), 16 * 5), dtype=np.int32)
mat[rec.c.to_numpy(), ((rec.wk.to_numpy() - 1) * 5 + rec.band.to_numpy()).astype(int)] = rec.n.to_numpy(dtype=np.int32)
city_idx = np.array([cities.index(x) for x in cu.city], dtype=np.int8)
group_idx = np.array([groups.index(x) for x in cu.g], dtype=np.int8)
rates = {}
for w0 in range(1, 17):
    for w1 in range(w0, 17):
        for band_key in ["all", "day", "0", "1", "2", "3", "4"]:
            cols = [((w - 1) * 5 + b) for w in range(w0, w1 + 1) for b in range(5)
                    if band_key == "all" or (band_key == "day" and b > 0) or (band_key.isdigit() and b == int(band_key))]
            totals = mat[:, cols].sum(axis=1)
            for ci in [-1, 0, 1, 2, 3]:
                city_mask = np.ones(len(cu), dtype=bool) if ci < 0 else city_idx == ci
                for gi in [-1, 0, 1]:
                    mask = city_mask if gi < 0 else city_mask & (group_idx == gi)
                    customers = int(np.count_nonzero(mask & (totals >= 1)))
                    repeaters = int(np.count_nonzero(mask & (totals >= 2)))
                    rates[f"{w0}:{w1}:{ci}:{band_key}:{gi}"] = {
                        "customers": customers, "repeaters": repeaters,
                        "pct": round(100 * repeaters / customers, 6) if customers else None
                    }
(D / "repeat_rates.json").write_text(json.dumps({"definition": "customers with 2+ delivered orders in selected slice / customers with 1+ delivered orders in selected slice", "rates": rates}, separators=(",", ":")))
print(len(rows), "cube rows;", len(rates), "aggregated repeat-rate slices")
for f in ["cube.json", "repeat_rates.json"]: print(f, round((D / f).stat().st_size / 1e6, 2), "MB")
