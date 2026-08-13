"""TaxiFlow analytics dashboard — Phase 10.

A Streamlit app that visualizes the SQL analytics results produced by
Phase 7 (`python -m src.analytics.runner`). It reads the saved CSVs from
`reports/analytics/` so it works offline after a pipeline run, and can also
execute ANY query from `sql/analytics/` live against PostgreSQL.

Run:
    pip install streamlit plotly
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import streamlit as st

# Make project root importable for live SQL execution.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

ANALYTICS_DIR = PROJECT_ROOT / "reports" / "analytics"
SQL_DIR = PROJECT_ROOT / "sql" / "analytics"

st.set_page_config(page_title="TaxiFlow Analytics", layout="wide")
st.title("🚕 TaxiFlow — NYC Yellow Taxi Analytics")


@st.cache_data(ttl=60)
def load_csv(name: str) -> pd.DataFrame | None:
    path = ANALYTICS_DIR / f"{name}.csv"
    if not path.exists():
        return None
    return pd.read_csv(path)


def sidebar_status() -> None:
    st.sidebar.markdown("### Data source")
    mode = st.sidebar.radio(
        "Source mode",
        ["Offline CSVs (reports/analytics)", "Live PostgreSQL query"],
        index=0,
    )
    return mode


def render_offline() -> None:
    """Render charts from the saved analytics CSVs."""
    query_names = [
        ("01_daily_trips", "Daily trips & fares"),
        ("02_hourly_demand", "Hourly demand"),
        ("03_zone_summary", "Top zones"),
        ("04_vendor_comparison", "Vendor comparison"),
        ("05_payment_mix", "Payment mix"),
        ("06_tip_behavior", "Tip behavior"),
        ("07_speed_analysis", "Speed by hour"),
    ]

    available = [(n, label) for n, label in query_names if (ANALYTICS_DIR / f"{n}.csv").exists()]
    if not available:
        st.warning(
            "No analytics CSVs found in `reports/analytics/`. "
            "Run `python -m src.analytics.runner` first."
        )
        return

    # ── KPI cards ────────────────────────────────────────────────────
    summary_path = ANALYTICS_DIR / "analytics_summary.json"
    if summary_path.exists():
        import json
        s = json.loads(summary_path.read_text())
        c1, c2, c3 = st.columns(3)
        c1.metric("Queries run", s.get("total_queries", 0))
        c2.metric("Succeeded", s.get("ok", 0))
        c3.metric("Total time (s)", round(s.get("total_elapsed_s", 0), 2))
        st.divider()

    # ── Charts ────────────────────────────────────────────────────────
    daily = load_csv("01_daily_trips")
    if daily is not None:
        st.subheader("📈 Daily trips & average fare")
        c1, c2 = st.columns(2)
        with c1:
            st.line_chart(daily.set_index("pickup_date")["trips"])
        with c2:
            st.line_chart(daily.set_index("pickup_date")["avg_fare"])

    hourly = load_csv("02_hourly_demand")
    if hourly is not None:
        st.subheader("🕐 Hourly demand (weekday vs weekend)")
        pivot = hourly.pivot_table(
            index="pickup_hour", columns="is_weekend", values="trips", fill_value=0
        )
        pivot.columns = ["weekday", "weekend"]
        st.bar_chart(pivot)

    zones = load_csv("03_zone_summary")
    if zones is not None:
        st.subheader("🗺️ Top zones")
        ztype = st.radio("Zone type", ["pickup", "dropoff"], horizontal=True)
        sub = zones[zones["zone_type"] == ztype].head(15)
        st.dataframe(sub, use_container_width=True)
        st.bar_chart(sub.set_index("zone")["trips"])

    vendor = load_csv("04_vendor_comparison")
    if vendor is not None:
        st.subheader("🏷️ Vendor comparison")
        c1, c2 = st.columns(2)
        with c1:
            st.dataframe(vendor, use_container_width=True)
        with c2:
            st.bar_chart(vendor.set_index("vendor_name")["market_share_pct"])

    payment = load_csv("05_payment_mix")
    if payment is not None:
        st.subheader("💳 Payment mix")
        fig_df = payment.set_index("payment_name")["share_pct"]
        st.bar_chart(fig_df)

    tip = load_csv("06_tip_behavior")
    if tip is not None:
        st.subheader("💰 Avg tip % by hour and distance bucket")
        pivot = tip.pivot_table(
            index="pickup_hour", columns="distance_bucket", values="avg_tip_pct", fill_value=0
        )
        st.line_chart(pivot)

    speed = load_csv("07_speed_analysis")
    if speed is not None:
        st.subheader("🏎️ Average speed by pickup hour")
        st.line_chart(speed.set_index("pickup_hour")["avg_speed_mph"])


def render_live() -> None:
    """Run a chosen .sql file live against PostgreSQL and show the result."""
    sql_files = sorted(SQL_DIR.glob("*.sql"))
    if not sql_files:
        st.warning("No .sql files found in `sql/analytics/`.")
        return

    choice = st.selectbox("Pick a query", [f.name for f in sql_files])
    if not st.button("Run query"):
        return

    from sqlalchemy import text
    from src.database.connection import init_db

    sql = (SQL_DIR / choice).read_text().strip().rstrip(";").strip()
    engine, _ = init_db()
    with engine.connect() as conn:
        df = pd.read_sql_query(text(sql), conn)
    st.success(f"{len(df):,} rows")
    st.dataframe(df, use_container_width=True)


def main() -> None:
    mode = sidebar_status()
    if mode.startswith("Offline"):
        render_offline()
    else:
        render_live()


if __name__ == "__main__":
    main()
