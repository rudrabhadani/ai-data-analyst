"""Profiles a dataset and answers plain-English questions about it.

The model never writes or runs code. It returns a small JSON *query plan*
(filter -> group -> aggregate -> sort) that is validated against the real
columns and executed with pandas, so answers are safe and reproducible.
"""
import pandas as pd

import llm

AGGS = ["sum", "mean", "count", "min", "max", "nunique"]
OPS = ["==", "!=", ">", ">=", "<", "<=", "contains"]
GRAINS = ["none", "day", "week", "month", "quarter", "year"]


def _is_text(s: pd.Series) -> bool:
    return (pd.api.types.is_object_dtype(s) or pd.api.types.is_string_dtype(s)
            or isinstance(s.dtype, pd.CategoricalDtype))


def load(file) -> pd.DataFrame:
    name = getattr(file, "name", str(file)).lower()
    df = pd.read_excel(file) if name.endswith((".xlsx", ".xls")) else pd.read_csv(file)
    for c in df.columns:                              # parse date-like text columns
        if _is_text(df[c]) and any(k in c.lower() for k in ("date", "time", "day", "month")):
            parsed = pd.to_datetime(df[c], errors="coerce")
            if parsed.notna().mean() > 0.9:
                df[c] = parsed
    return df


def profile(df: pd.DataFrame) -> dict:
    num = [c for c in df.select_dtypes("number").columns if not c.lower().endswith("id")]
    dates = list(df.select_dtypes("datetime").columns)
    cats = [c for c in df.columns if _is_text(df[c]) or df[c].dtype == bool]
    cats = [c for c in cats if 1 < df[c].nunique() <= 30]
    return {"rows": len(df), "numeric": num, "dates": dates, "categorical": cats,
            "missing": {c: int(n) for c, n in df.isna().sum().items() if n}}


def schema_text(df: pd.DataFrame) -> str:
    lines = []
    for c in df.columns:
        s = df[c]
        if pd.api.types.is_numeric_dtype(s) and s.dtype != bool:
            lines.append(f"- {c} (number, min {s.min():.4g}, max {s.max():.4g})")
        elif pd.api.types.is_datetime64_any_dtype(s):
            lines.append(f"- {c} (date, {s.min():%Y-%m-%d} to {s.max():%Y-%m-%d})")
        else:
            vals = ", ".join(map(str, s.dropna().unique()[:12]))
            lines.append(f"- {c} (text, {s.nunique()} values, e.g. {vals})")
    return "\n".join(lines)


def plan_schema(cols: list[str]) -> dict:
    return {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "filters": {"type": "array", "items": {
                "type": "object",
                "properties": {"column": {"type": "string", "enum": cols},
                               "op": {"type": "string", "enum": OPS},
                               "value": {"type": "string"}},
                "required": ["column", "op", "value"], "additionalProperties": False}},
            "group_by": {"type": "array", "items": {"type": "string", "enum": cols}},
            "time_grain": {"type": "string", "enum": GRAINS},
            "metric_column": {"type": "string", "enum": cols},
            "aggregation": {"type": "string", "enum": AGGS},
            "sort": {"type": "string", "enum": ["desc", "asc", "none"]},
            "limit": {"type": "integer"},
            "chart": {"type": "string", "enum": ["bar", "line", "table", "number"]},
        },
        "required": ["title", "filters", "group_by", "time_grain", "metric_column", "aggregation",
                     "sort", "limit", "chart"],
        "additionalProperties": False,
    }


PLAN_SYSTEM = """You turn a business question about a table into a query plan.
Use only the listed columns. Use time_grain (not group_by) to bucket a date column over time;
put the date column first in group_by when time_grain is not "none". limit 0 means no limit.
Choose chart: "number" for a single value, "line" for trends over time, "bar" for comparisons,
"table" otherwise. Write a short, clear title."""

INSIGHT_SYSTEM = """You are a sharp business analyst. Given a question and the exact result table,
write 2-3 sentences with the direct answer and the most useful observation. Quote real numbers
from the table. Do not speculate beyond the data."""


def run_plan(df: pd.DataFrame, plan: dict) -> pd.DataFrame:
    d = df.copy()
    for f in plan["filters"]:
        col, op, val = f["column"], f["op"], f["value"]
        s = d[col]
        if op == "contains":
            d = d[s.astype(str).str.contains(val, case=False, na=False)]
            continue
        if pd.api.types.is_datetime64_any_dtype(s):
            v = pd.to_datetime(val)
        elif s.dtype == bool:
            v = str(val).lower() in ("true", "1", "yes")
        elif pd.api.types.is_numeric_dtype(s):
            v = float(val)
        else:
            v = val
        d = d[{"==": s == v, "!=": s != v, ">": s > v, ">=": s >= v, "<": s < v, "<=": s <= v}[op]]

    metric, agg = plan["metric_column"], plan["aggregation"]
    keys = list(plan["group_by"])
    grain = plan["time_grain"]
    if grain != "none" and keys and pd.api.types.is_datetime64_any_dtype(d[keys[0]]):
        freq = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y"}[grain]
        d[keys[0]] = d[keys[0]].dt.to_period(freq).dt.start_time
    if not keys:
        return pd.DataFrame({f"{agg} of {metric}": [d[metric].agg(agg)]})
    out = d.groupby(keys, dropna=False)[metric].agg(agg).reset_index()
    out = out.rename(columns={metric: f"{agg} of {metric}"})
    val = out.columns[-1]
    if plan["sort"] != "none" and grain == "none":
        out = out.sort_values(val, ascending=plan["sort"] == "asc")
    if plan["limit"] > 0:
        out = out.head(plan["limit"])
    return out.reset_index(drop=True)


def ask(df: pd.DataFrame, question: str) -> dict:
    cols = [str(c) for c in df.columns]
    plan = llm.ask_json(PLAN_SYSTEM, f"Columns:\n{schema_text(df)}\n\nQuestion: {question}",
                        plan_schema(cols))
    result = run_plan(df, plan)
    insight = llm.ask_json(
        INSIGHT_SYSTEM, f"Question: {question}\n\nResult:\n{result.head(40).to_string(index=False)}",
        {"type": "object", "properties": {"insight": {"type": "string"}},
         "required": ["insight"], "additionalProperties": False})["insight"]
    return {"plan": plan, "result": result, "insight": insight}
