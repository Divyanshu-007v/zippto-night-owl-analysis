# Zippto Night Owl — Business Analytics Case Study

**Can midnight grocery delivery grow without sacrificing profitability?**

An end-to-end business analytics project investigating Zippto's midnight-to-4 AM grocery delivery service across four cities. The analysis combines data cleaning, SQL, unit economics, customer behaviour and a randomized free-delivery experiment to turn operational data into business recommendations.

<p align="center">
  <a href="https://zippto-night-owl-devv.streamlit.app/"><strong>Live Dashboard</strong></a>
  &nbsp; · &nbsp;
  <a href="reports/Zippto_Night_Owl_Sage_Mist_Report.pdf"><strong>Read the Case Study</strong></a>
</p>

---

## The business question

Zippto introduced midnight grocery delivery across Bengaluru, Mumbai, Gurugram and Hyderabad.

The challenge was not simply to measure whether customers placed orders at night. It was to understand whether the service could operate sustainably after accounting for delivery, packaging and fixed night-store costs.

This project investigates three questions:

1. Is there meaningful demand for night delivery?
2. Which cities and operating conditions make it financially viable?
3. Does free delivery create profitable incremental demand?

## What the analysis found

| Finding | Result |
|---|---:|
| Night share of post-launch orders | 16.89% |
| Night average order value | ₹475.08 |
| Night on-time delivery | 80.31% |
| Night contribution margin / order | **−₹21.52** |
| Day contribution margin / order | +₹97.17 |
| Night customer repeat rate | 85.72% |
| Free-delivery order-frequency lift | +14.85% |
| Change in variable CM / assigned user | **−₹12.48** |

**The central insight:** Free delivery increased order frequency, but reduced contribution margin. More orders did not automatically mean more profit.

## City-level economics

| City | Night CM / order |
|---|---:|
| Bengaluru | −₹1.77 |
| Mumbai | −₹9.41 |
| Gurugram | −₹50.65 |
| Hyderabad | −₹52.14 |

Bengaluru was closest to break-even, while Hyderabad had the weakest per-order economics. This points towards city-specific operational changes rather than a blanket expansion strategy.

## Project workflow

**01 — Data quality and cleaning**
- Investigated duplicate order IDs and cross-source records.
- Standardized city names and timestamp conventions.
- Converted legacy POS timestamps to IST.
- Preserved valid refund records and excluded test orders.

**02 — Business analysis**
- Compared day and night performance.
- Calculated revenue, costs and contribution margin.
- Evaluated city, hour-band and weekly unit economics.
- Investigated repeat behaviour and delivery performance.

**03 — Experiment evaluation**
- Compared randomized control and free-delivery groups.
- Measured conversion, frequency, AOV and contribution margin.
- Used statistical tests and confidence intervals.
- Examined weekly changes in treatment lift.

**04 — Dashboard and recommendations**
- Built an interactive Streamlit dashboard.
- Created a concise business case study and CFO recommendation.
- Independently checked SQL and Python outputs across 23 validation checks.

## Tech stack

- **Python:** Pandas, NumPy, statistical analysis
- **SQL:** Data cleaning, aggregations and unit economics
- **Visualization:** Streamlit and interactive charts
- **Environment:** Jupyter Notebook
- **Version control:** Git and GitHub

## Repository structure

```text
zippto-night-owl-analysis/
│
├── dashboard/       # Interactive dashboard
├── data/
│   ├── outputs/     # Aggregated analysis outputs
│   └── processed/   # Cleaned data (where applicable)
├── notebooks/       # Exploration and business analysis
├── report/          # Final case study PDF
├── sql/             # SQL analysis and queries
├── src/             # Python scripts and utilities
│
├── README.md
└── requirements.txt
```

## Reproducing the analysis

Clone the repository:

```bash
git clone https://github.com/Divyanshu-007v/zippto-night-owl-analysis.git
cd zippto-night-owl-analysis
```

Create and activate a virtual environment, then install the dependencies:

```bash
python -m venv venv
```

```bash
# Windows
venv\Scripts\activate
```

```bash
pip install -r requirements.txt
```

Run the dashboard:

```bash
streamlit run dashboard/streamlit_app.py
```

The original raw dataset is not included in this public repository. Reproducing the complete analysis requires access to the source data.

## Business recommendation

Avoid a blanket free-delivery rollout. Prioritize operating improvements in Bengaluru and Mumbai, investigate the larger cost gaps in Hyderabad and Gurugram, and evaluate future incentives using incremental contribution margin rather than order growth alone.

---

*This project is an analytical case study based on the supplied business dataset and its cost assumptions. Results describe the observed launch period and should not be interpreted as a forecast.*