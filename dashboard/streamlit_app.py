"""Zippto Night Owl interactive dashboard. Run: streamlit run dashboard/streamlit_app.py"""
import json
import pathlib
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl Dashboard", layout="wide")
HERE = pathlib.Path(__file__).resolve().parent
BANDS = ["Night 00-04", "Morning 04-11", "Midday 11-16", "Evening 16-22", "Late 22-24"]

@st.cache_data
def load_data():
    cube = json.loads((HERE / "cube.json").read_text(encoding="utf-8"))
    repeat = json.loads((HERE / "repeat_rates.json").read_text(encoding="utf-8"))["rates"]
    meta = cube["meta"]
    df = pd.DataFrame(cube["rows"], columns=meta["cols"]).rename(columns={"store": "store_alloc", "st": "store_idx"})
    df["store"] = df["store_idx"].map(lambda i: meta["stores"][i]["id"])
    df["city"] = df["store_idx"].map(lambda i: meta["stores"][i]["city"])
    df["band"] = pd.cut(df["hr"], [-1, 3, 10, 15, 21, 23], labels=BANDS)
    df["group"] = df["g"].map({0: "Control", 1: "Free delivery"})
    return meta, df, repeat

def margin_by(d, dimension, include_shared_store_cost=True):
    grouped = d.groupby(dimension, observed=True).agg(
        orders=("n", "sum"), net_revenue=("nr", "sum"),
        rider_cost=("rider", "sum"), store_cost=("store_alloc", "sum")
    )
    fixed = grouped["store_cost"] if include_shared_store_cost else 0
    return ((grouped["net_revenue"] - grouped["rider_cost"] - 7.0 * grouped["orders"] - fixed)
            / grouped["orders"].replace(0, np.nan)).rename("CM / order (₹)")

def repeat_rate(repeat, w0, w1, city, band, group):
    city_idx = -1 if city == "All cities" else meta["cities"].index(city)
    group_idx = {"Both groups": -1, "Control": 0, "Free delivery": 1}[group]
    band_key = "all" if band == "All hours" else "day" if band == "Day (all other hours)" else str(BANDS.index(band))
    item = repeat[f"{w0}:{w1}:{city_idx}:{band_key}:{group_idx}"]
    return item["pct"], item["customers"], item["repeaters"]

def kpis(d, include_shared_store_cost=True):
    n = int(d["n"].sum())
    gmv = float(d["gmv"].sum())
    net_revenue = float(d["nr"].sum())
    variable_cm = net_revenue - float(d["rider"].sum()) - 7.0 * n
    store_cost = float(d["store_alloc"].sum()) if include_shared_store_cost else 0.0
    cm = variable_cm - store_cost
    return {"orders": n, "gmv": gmv, "aov": gmv / n if n else np.nan,
            "cm_po": cm / n if n else np.nan, "cm": cm,
            "ontime": 100 * float(d["ontime"].sum()) / n if n else np.nan,
            "refund": 100 * float(d["refund"].sum()) / gmv if gmv else np.nan}

meta, df, repeat = load_data()
st.title("Zippto Night Owl — Performance Dashboard")
st.caption("Cleaned delivered orders across 16 weeks | All timestamps in IST | Night service: 00:00–04:00, launched 28 Sep 2026")
with st.sidebar:
    st.header("Filters")
    w0, w1 = st.slider("Week range", 1, 16, (9, 16))
    city = st.selectbox("City", ["All cities"] + meta["cities"])
    band = st.selectbox("Hour band", ["All hours", "Day (all other hours)"] + BANDS)
    group = st.selectbox("Experiment group", ["Both groups", "Control", "Free delivery"])

def select(d, ignore=()):
    m = np.ones(len(d), dtype=bool)
    if "week" not in ignore: m &= d["wk"].between(w0, w1).to_numpy()
    if "city" not in ignore and city != "All cities": m &= (d["city"] == city).to_numpy()
    if "band" not in ignore and band != "All hours":
        m &= (d["band"] != BANDS[0]).to_numpy() if band.startswith("Day") else (d["band"] == band).to_numpy()
    if "group" not in ignore and group != "Both groups": m &= (d["group"] == group).to_numpy()
    return d[m]

selected = select(df)
# Shared night-store costs are business-level fixed costs, not caused by experiment assignment.
# Show fully loaded CM for both groups; show variable CM when one randomized group is selected.
include_store = group == "Both groups"
K = kpis(selected, include_shared_store_cost=include_store)
rr, repeat_customers, repeaters = repeat_rate(repeat, w0, w1, city, band, group)
margin_label = "Fully loaded CM / order" if include_store else "Variable CM / order"
cols = st.columns(6)
cols[0].metric("Delivered orders", f"{K['orders']:,}")
cols[1].metric("GMV", f"₹{K['gmv']/1e7:.2f} Cr")
cols[2].metric("AOV", f"₹{K['aov']:,.2f}" if K['orders'] else "—")
cols[3].metric(margin_label, f"₹{K['cm_po']:,.2f}" if K['orders'] else "—")
cols[4].metric("Repeat rate", f"{rr:.1f}%" if rr is not None else "—")
cols[5].metric("On-time delivery", f"{K['ontime']:.1f}%" if K['orders'] else "—")
st.caption(f"Repeat rate: {repeaters:,} repeat customers out of {repeat_customers:,} customers with at least one delivered order in the selected slice. Refund rate is available in the detail table/calculation layer.")
if not include_store:
    st.info("A single experiment group is selected. Margin excludes shared fixed night-store costs so the randomized groups are compared on variable contribution, not an arbitrary allocation of shared costs.")

a, b = st.columns(2)
a.subheader("Contribution margin per order by hour band")
by_band = margin_by(select(df, ignore=("band",)), "band", include_store)
a.bar_chart(by_band)
b.subheader("Contribution margin per order by city")
by_city = margin_by(select(df, ignore=("city",)), "city", include_store)
b.bar_chart(by_city)

a, b = st.columns(2)
a.subheader("Delivered orders by week")
a.bar_chart(select(df, ignore=("week",)).groupby("wk")["n"].sum())
b.subheader("Night experiment — orders per assigned user")
night = df[(df["hr"] < 4) & (df["wk"] >= meta["launch_week"])].copy()
if city != "All cities": night = night[night["city"] == city]
users = np.sum(np.array(meta["assigned_users"])[[meta["cities"].index(city)] if city != "All cities" else slice(None)], axis=0)
weekly = night.groupby(["wk", "g"])["n"].sum().unstack().reindex(range(meta["launch_week"], meta["weeks"] + 1), fill_value=0).fillna(0)
weekly.columns = weekly.columns.astype(int)
trend = pd.DataFrame({"Control": weekly.get(0, 0) / users[0], "Free delivery": weekly.get(1, 0) / users[1]})
b.line_chart(trend)
b.caption("This experiment trend always compares both groups across all post-launch night weeks; it honors the city filter, but intentionally ignores the selected week, hour-band and experiment-group filters.")

st.subheader("Store-level drilldown")
stores = select(df).groupby(["store", "city"], as_index=False).agg(
    orders=("n", "sum"), gmv=("gmv", "sum"), nr=("nr", "sum"), rider=("rider", "sum"),
    store_cost=("store_alloc", "sum"), ontime=("ontime", "sum"), refund=("refund", "sum"))
stores = stores[stores["orders"] > 0].copy()
stores["aov"] = stores["gmv"] / stores["orders"]
stores["cm_po"] = (stores["nr"] - stores["rider"] - 7 * stores["orders"] - (stores["store_cost"] if include_store else 0)) / stores["orders"]
stores["on_time_%"] = 100 * stores["ontime"] / stores["orders"]
stores["refund_rate_%"] = 100 * stores["refund"] / stores["gmv"].replace(0, np.nan)
stores["margin_type"] = "Fully loaded" if include_store else "Variable"
st.dataframe(stores[["store", "city", "orders", "aov", "cm_po", "on_time_%", "refund_rate_%", "margin_type"]].sort_values("cm_po"), width="stretch", hide_index=True)

with st.expander("Metric definitions"):
    st.markdown("""
    - **GMV:** gross merchandise value of delivered orders.
    - **AOV:** GMV ÷ delivered orders.
    - **Variable contribution:** 22% × (GMV − discounts) + delivery fees − rider cost − ₹7 packaging per order.
    - **Fully loaded contribution:** variable contribution minus allocated night-store fixed costs (₹2,300 per night-enabled store-night, including empty store-nights).
    - **On-time:** delivered within or before the promised minutes.
    - **Repeat rate:** customers with at least two delivered orders in the selected slice ÷ customers with at least one.
    - **Refund rate:** refunded GMV linked to original orders ÷ GMV.
    - When a single experiment arm is selected, CM excludes shared fixed store costs to avoid treating those costs as caused by the randomized offer.
    """)
