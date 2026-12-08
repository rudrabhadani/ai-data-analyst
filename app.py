"""Streamlit UI: instant dashboard for any CSV/Excel + plain-English questions."""
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

try:                                   # Streamlit Cloud secrets -> env
    os.environ.setdefault("ANTHROPIC_API_KEY", st.secrets.get("ANTHROPIC_API_KEY", ""))
except Exception:
    pass

import analyst
import llm

HERE = Path(__file__).parent
SAMPLE = HERE / "sample_data" / "store_sales.csv"
ACCENT = "#2a6fdb"
st.set_page_config(page_title="AI Data Analyst", page_icon="📊", layout="wide")

# Ready-made plans so the sample questions also work in demo mode (no API key)
PRESETS = {
    "Which product made the most revenue?": dict(
        title="Revenue by product", filters=[], group_by=["product"], time_grain="none",
        metric_column="revenue", aggregation="sum", sort="desc", limit=10, chart="bar"),
    "How did monthly revenue change in 2025?": dict(
        title="Monthly revenue", filters=[], group_by=["date"], time_grain="month",
        metric_column="revenue", aggregation="sum", sort="none", limit=0, chart="line"),
    "Which region has the highest return rate?": dict(
        title="Return rate by region", filters=[], group_by=["region"], time_grain="none",
        metric_column="returned", aggregation="mean", sort="desc", limit=0, chart="bar"),
    "What is the average order value on the Mobile App?": dict(
        title="Average order value - Mobile App",
        filters=[{"column": "channel", "op": "==", "value": "Mobile App"}], group_by=[],
        time_grain="none", metric_column="revenue", aggregation="mean", sort="none", limit=0,
        chart="number"),
}


def chart(df: pd.DataFrame, kind: str):
    x, y = df.columns[0], df.columns[-1]
    if kind == "number" or len(df.columns) == 1:
        st.metric(df.columns[-1], f"{df.iloc[0, -1]:,.2f}")
    elif kind == "line":
        st.altair_chart(alt.Chart(df).mark_line(point=True, strokeWidth=2, color=ACCENT).encode(
            x=alt.X(x, title=None), y=alt.Y(y, title=y), tooltip=list(df.columns)), width="stretch")
    elif kind == "bar":
        st.altair_chart(alt.Chart(df).mark_bar(color=ACCENT, cornerRadiusEnd=4).encode(
            y=alt.Y(f"{x}:N", sort="-x", title=None), x=alt.X(y, title=y),
            tooltip=list(df.columns)), width="stretch")
    shown = df.copy()
    for c in shown.select_dtypes("datetime").columns:       # drop the 00:00:00 time part
        shown[c] = shown[c].dt.date
    st.dataframe(shown, hide_index=True, width="stretch")


with st.sidebar:
    st.header("Data")
    up = st.file_uploader("Upload CSV or Excel", type=["csv", "xlsx", "xls"])
    if llm.available():
        st.success(f"AI mode · {llm.MODEL}\n\nAsk anything about your data.")
    else:
        st.warning("Demo mode - dashboard + sample questions. Set ANTHROPIC_API_KEY to ask "
                   "your own questions.")

df = analyst.load(up) if up else analyst.load(SAMPLE)
prof = analyst.profile(df)
st.title("📊 AI Data Analyst")
st.caption(f"{'Your file' if up else 'Sample: fictional online store, 2025'} · "
           f"{prof['rows']:,} rows · {len(df.columns)} columns")

tab_dash, tab_ask = st.tabs(["Dashboard", "Ask a question"])

with tab_dash:
    if not prof["numeric"]:
        st.info("No numeric columns found to chart.")
    else:
        default = next((c for c in prof["numeric"] if c.lower() in ("revenue", "sales", "amount", "total")),
                       prof["numeric"][0])
        c1, c2 = st.columns(2)
        metric = c1.selectbox("Metric", prof["numeric"], index=prof["numeric"].index(default))
        dim = c2.selectbox("Break down by", prof["categorical"] or ["(none)"])
        k = st.columns(4)
        k[0].metric(f"Total {metric}", f"{df[metric].sum():,.0f}")
        k[1].metric(f"Average {metric}", f"{df[metric].mean():,.2f}")
        k[2].metric("Rows", f"{len(df):,}")
        if prof["dates"]:
            dcol = prof["dates"][0]
            k[3].metric("Period", f"{df[dcol].min():%b %y} – {df[dcol].max():%b %y}")
            trend = (df.set_index(dcol)[metric].resample("MS").sum().reset_index())
            st.subheader(f"{metric} by month")
            st.altair_chart(alt.Chart(trend).mark_area(
                line={"color": ACCENT, "strokeWidth": 2}, color=ACCENT, opacity=0.15).encode(
                x=alt.X(dcol, title=None), y=alt.Y(metric, title=None),
                tooltip=[alt.Tooltip(dcol, format="%b %Y"), alt.Tooltip(metric, format=",.0f")]),
                width="stretch")
        if dim != "(none)":
            by = df.groupby(dim)[metric].sum().sort_values(ascending=False).head(10).reset_index()
            st.subheader(f"{metric} by {dim}")
            st.altair_chart(alt.Chart(by).mark_bar(color=ACCENT, cornerRadiusEnd=4).encode(
                y=alt.Y(f"{dim}:N", sort="-x", title=None), x=alt.X(metric, title=None),
                tooltip=[dim, alt.Tooltip(metric, format=",.0f")]), width="stretch")
        if prof["missing"]:
            st.caption("Missing values: " + ", ".join(f"{c} ({n})" for c, n in prof["missing"].items()))

with tab_ask:
    presets = PRESETS if not up else {}
    if presets:
        st.write("Try a question:")
        cols = st.columns(len(presets))
        for col, q in zip(cols, presets):
            if col.button(q, width="stretch"):
                st.session_state.q = q
    q = st.text_input("Your question", value=st.session_state.get("q", ""),
                      placeholder="e.g. Top 5 products by revenue in Europe")
    if q:
        try:
            if q in presets:
                res = {"plan": presets[q], "result": analyst.run_plan(df, presets[q])}
                res["insight"] = analyst.ask(df, q)["insight"] if llm.available() else None
            elif llm.available():
                with st.spinner("Analysing…"):
                    res = analyst.ask(df, q)
            else:
                res = None
                st.info("Demo mode answers the sample questions above. Add an API key to ask anything.")
            if res:
                st.subheader(res["plan"]["title"])
                if res["insight"]:
                    st.success(res["insight"])
                chart(res["result"], res["plan"]["chart"])
                with st.expander("How this was calculated"):
                    st.json(res["plan"])
        except (llm.LLMError, KeyError, ValueError) as e:
            st.error(f"Couldn't answer that: {e}")
