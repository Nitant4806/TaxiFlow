"""TaxiFlow analytics dashboard — works for ANY dataset.

Auto-detects tables in PostgreSQL and shows relevant charts.
Also supports NYC taxi-specific analytics when available.

Run:
    pip install streamlit plotly
    streamlit run dashboard/app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

ANALYTICS_DIR = PROJECT_ROOT / "reports" / "analytics"

st.set_page_config(page_title="TaxiFlow Analytics", layout="wide")
st.title("TaxiFlow — Universal Analytics Dashboard")


@st.cache_data(ttl=60)
def get_tables() -> list[str]:
    """Get all user tables from PostgreSQL."""
    try:
        from sqlalchemy import text
        from src.database.connection import init_db

        engine, _ = init_db()
        with engine.connect() as conn:
            rows = conn.execute(text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                "ORDER BY table_name"
            )).fetchall()
        return [r[0] for r in rows]
    except Exception:
        return []


@st.cache_data(ttl=60)
def get_table_info(table_name: str) -> dict:
    """Get column names, types, and row count for a table."""
    from sqlalchemy import text
    from src.database.connection import init_db

    engine, _ = init_db()
    info = {"columns": [], "row_count": 0}

    with engine.connect() as conn:
        info["row_count"] = conn.execute(
            text(f"SELECT COUNT(*) FROM {table_name}")
        ).scalar_one()

        cols = conn.execute(text(
            "SELECT column_name, data_type FROM information_schema.columns "
            "WHERE table_name = :t AND table_schema = 'public' "
            "ORDER BY ordinal_position"
        ), {"t": table_name}).fetchall()
        info["columns"] = [{"name": r[0], "type": r[1]} for r in cols]

    return info


@st.cache_data(ttl=60)
def query_table(table_name: str, limit: int = 10000) -> pd.DataFrame:
    """Load table data into DataFrame."""
    from sqlalchemy import text
    from src.database.connection import init_db

    engine, _ = init_db()
    with engine.connect() as conn:
        return pd.read_sql_query(text(f"SELECT * FROM {table_name} LIMIT {limit}"), conn)


def render_generic_dashboard(table_name: str) -> None:
    """Auto-generate charts for ANY table."""
    info = get_table_info(table_name)
    df = query_table(table_name)

    # KPI cards
    c1, c2, c3 = st.columns(3)
    c1.metric("Rows", f"{info['row_count']:,}")
    c2.metric("Columns", len(info["columns"]))

    numeric_cols = [c["name"] for c in info["columns"] if "int" in c["type"] or "float" in c["type"] or "numeric" in c["type"]]
    text_cols = [c["name"] for c in info["columns"] if "char" in c["type"] or "text" in c["type"]]
    c3.metric("Numeric cols", len(numeric_cols))
    st.divider()

    # Column info table
    st.subheader("Schema")
    st.dataframe(pd.DataFrame(info["columns"]), use_container_width=True)

    # Numeric distributions
    if numeric_cols:
        st.subheader("Numeric Distributions")
        selected_numeric = st.multiselect("Select numeric columns", numeric_cols, default=numeric_cols[:4])
        if selected_numeric:
            for col in selected_numeric:
                if col in df.columns:
                    st.write(f"**{col}**")
                    c1, c2, c3 = st.columns(3)
                    c1.metric("Min", f"{df[col].min():.2f}")
                    c2.metric("Avg", f"{df[col].mean():.2f}")
                    c3.metric("Max", f"{df[col].max():.2f}")
                    st.bar_chart(df[col].dropna(), bins=30)

    # Text column distributions
    if text_cols:
        st.subheader("Categorical Distributions")
        selected_text = st.multiselect("Select text columns", text_cols, default=text_cols[:3])
        for col in selected_text:
            if col in df.columns:
                top_vals = df[col].value_counts().head(10)
                st.write(f"**{col}** (top 10)")
                st.bar_chart(top_vals)

    # Correlation heatmap (numeric only)
    if len(numeric_cols) >= 2:
        st.subheader("Correlation Matrix")
        corr_df = df[numeric_cols].corr()
        st.dataframe(corr_df.style.background_gradient(cmap="RdYlGn"), use_container_width=True)

    # Raw data sample
    st.subheader("Raw Data (first 100 rows)")
    st.dataframe(df.head(100), use_container_width=True)

    # Download
    csv = df.to_csv(index=False)
    st.download_button("Download CSV", csv, f"{table_name}.csv", "text/csv")


def render_nyc_taxi_dashboard() -> None:
    """NYC taxi-specific analytics (original charts)."""
    st.subheader("NYC Yellow Taxi Analytics")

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
        st.warning("No NYC taxi analytics found. Run `python -m src.analytics.runner` first.")
        return

    # KPI cards
    summary_path = ANALYTICS_DIR / "analytics_summary.json"
    if summary_path.exists():
        s = json.loads(summary_path.read_text())
        c1, c2, c3 = st.columns(3)
        c1.metric("Queries run", s.get("total_queries", 0))
        c2.metric("Succeeded", s.get("ok", 0))
        c3.metric("Total time (s)", round(s.get("total_elapsed_s", 0), 2))
        st.divider()

    for name, label in available:
        df = pd.read_csv(ANALYTICS_DIR / f"{name}.csv")
        st.subheader(label)
        st.dataframe(df, use_container_width=True)
        # Auto-chart first numeric column
        numeric = df.select_dtypes(include=["number"]).columns
        if len(numeric) > 0:
            idx_col = df.columns[0] if df.columns[0] in df.index or df.columns[0] not in numeric else None
            if idx_col and idx_col in df.columns:
                st.bar_chart(df.set_index(idx_col)[numeric[0]])
            else:
                st.bar_chart(df[numeric[0]])


def render_live_query() -> None:
    """Run custom SQL query."""
    st.subheader("Live SQL Query")
    sql = st.text_area("Enter SQL query", "SELECT COUNT(*) FROM taxi_trips")
    if st.button("Run"):
        try:
            from sqlalchemy import text
            from src.database.connection import init_db

            engine, _ = init_db()
            with engine.connect() as conn:
                df = pd.read_sql_query(text(sql), conn)
            st.success(f"{len(df):,} rows")
            st.dataframe(df, use_container_width=True)
        except Exception as e:
            st.error(f"Error: {e}")


def main():
    # Sidebar
    st.sidebar.markdown("### Navigation")
    tables = get_tables()

    if not tables:
        st.warning("No tables found in PostgreSQL. Run the pipeline first.")
        return

    # Check for NYC taxi table
    has_taxi = "taxi_trips" in tables

    # Navigation
    if has_taxi:
        view = st.sidebar.radio("View", ["All Datasets", "NYC Taxi Analytics", "Custom SQL"])
    else:
        view = st.sidebar.radio("View", ["All Datasets", "Custom SQL"])

    if view == "All Datasets":
        st.subheader("All Datasets in Database")
        selected = st.selectbox("Select a table", tables)
        if selected:
            render_generic_dashboard(selected)

    elif view == "NYC Taxi Analytics" and has_taxi:
        render_nyc_taxi_dashboard()

    elif view == "Custom SQL":
        render_live_query()


if __name__ == "__main__":
    main()
