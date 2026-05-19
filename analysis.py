# Data analysis

import re
import io
import os
import math
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

from openai import OpenAI

# Load the API key.
from dotenv import load_dotenv
load_dotenv()

TOP_NUM = 5  # Top numeric columns
TOP_CAT = 3  # Top categorical columns

NUM_COEFF = [0.5, 0.3, 0.2]  # Weights: [variance, skewness, kurtosis]
CAT_COEFF = [15, 0.6, 0.4]  # Weights: [cardinality bonus, value count spread, uniqueness penalty]

THR_NUM = 0.15  # Correlation threshold
THR_CAT = 0.25  # Group mean spread threshold
N_FINDINGS = 6  # Max findings to return

MAX_SCATTER_POINTS = 2000


def _safe(x):
    """ Float conversion that turns NaN/Inf into None.
    """
    if x is None:
        return None
    try:
        f = float(x)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


"""
I/O
"""

def load(content: bytes, f: str) -> pd.DataFrame:
    # Check if the file is an Excel table.
    if '.xls' in f \
        and f.rsplit(".", 1)[-1].lower().startswith('xls'):
        return pd.read_excel(io.BytesIO(content))
    
    # Read assuming CSV. Auto-detect separator.
    return pd.read_csv(io.BytesIO(content), sep=None, engine="python")


"""
Data cleaning
"""

def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.dropna(how='all', inplace=True)
    df.drop_duplicates(inplace=True)

    to_drop = []
    code_pattern = re.compile(r"[A-Z].*\d|\d.*[A-Z]|[./]")

    for col in df.columns:
        series = df[col].dropna()
        n = len(series)
        if n == 0:
            to_drop.append(col)
            continue

        n_unique = series.nunique()
        vc = series.value_counts()
        uniqueness = n_unique / n
        singletons = (vc == 1).sum() / n_unique if n_unique else 0
        top_freq = vc.iloc[0] / n if len(vc) else 0

        if uniqueness > 0.9:
            to_drop.append(col)
        elif uniqueness > 0.4 and singletons > 0.5 and top_freq < 0.05:
            to_drop.append(col)
        elif uniqueness > 0.4:
            if series.astype(str).apply(lambda x: bool(code_pattern.search(x))).mean() > 0.3:
                to_drop.append(col)

    df.drop(columns=to_drop, inplace=True)
    return df


"""
Type conversion
"""

def convert_types(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in df.columns:
        if df[col].dtype != "object":
            continue
        try:
            df[col] = pd.to_numeric(df[col], errors="raise")
            continue
        except Exception:
            pass
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                df[col] = pd.to_datetime(df[col], format=fmt, errors="raise")
                break
            except Exception:
                pass
        else:
            df[col] = df[col].astype("string")
    return df


# ── Feature scoring ──────────────────────────────────────────────────────────

def score_columns(df: pd.DataFrame) -> tuple[list[str], list[str]]:
    num_cols = df.select_dtypes(include="number").columns.tolist()
    cat_cols = df.select_dtypes(include="string").columns.tolist()

    top_num: list[str] = []
    if num_cols:
        scores: dict[str, float] = {}
        for col in num_cols:
            mean = df[col].mean()
            var_norm = df[col].var() / abs(mean) if mean != 0 else 0
            score = (
                NUM_COEFF[0] * var_norm
                + NUM_COEFF[1] * abs(df[col].skew())
                + NUM_COEFF[2] * abs(df[col].kurt())
            )
            scores[col] = _safe(score) or 0
        top_num = sorted(scores, key=scores.__getitem__, reverse=True)[:TOP_NUM]

    top_cat: list[str] = []
    if cat_cols:
        scores = {}
        for col in cat_cols:
            n_unique = df[col].nunique()
            vc = df[col].value_counts()
            if len(vc) == 0:
                scores[col] = 0.0
                continue
            top_ratio = vc.iloc[0] / len(df[col].dropna())
            if top_ratio > 0.9:
                scores[col] = 0.0
            else:
                card = 1.0 if 2 <= n_unique <= CAT_COEFF[0] else 0.3
                scores[col] = _safe(CAT_COEFF[1] * vc.std() + CAT_COEFF[2] * card) or 0
        top_cat = sorted(scores, key=scores.__getitem__, reverse=True)[:TOP_CAT]

    return top_num, top_cat


# ── Relationship finding ─────────────────────────────────────────────────────

def find_relationships(
    df: pd.DataFrame, top_num: list[str], top_cat: list[str]
) -> list[dict]:
    findings: list[dict] = []
    dt_cols = df.select_dtypes(include="datetime").columns.tolist()

    # Numeric–numeric correlations
    if len(top_num) >= 2:
        corr = df[top_num].corr()
        for a, b in combinations(top_num, 2):
            val = corr.loc[a, b]
            if abs(val) > THR_NUM:
                findings.append({"type": "corr", "cols": [a, b], "val": _safe(val), "str": _safe(abs(val))})

    # Categorical–numeric group means
    for cat in top_cat:
        for num in top_num:
            means = df.groupby(cat)[num].mean()
            spread = means.std()
            if not (spread > 0):
                continue
            spread_norm = spread / df[num].std()
            if spread_norm > THR_CAT:
                findings.append({
                    "type": "group_mean",
                    "cols": [cat, num],
                    "val": {str(k): _safe(v) for k, v in means.items()},
                    "str": _safe(spread_norm),
                })

    # Datetime–numeric time series
    for dt in dt_cols:
        for num in top_num:
            findings.append({"type": "time_series", "cols": [dt, num], "val": None, "str": 1.0})

    findings.sort(key=lambda f: f["str"] or 0, reverse=True)
    findings = findings[:N_FINDINGS]

    if top_num:
        findings.append({"type": "dist", "cols": [top_num[0]], "val": None, "str": 1.0})
    if top_cat:
        findings.append({"type": "val_counts", "cols": [top_cat[0]], "val": None, "str": 1.0})

    return findings


# ── Chart data builder ───────────────────────────────────────────────────────

def build_chart_data(df: pd.DataFrame, findings: list[dict]) -> list[dict]:
    charts: list[dict] = []

    for f in findings:
        ftype, cols = f["type"], f["cols"]
 
        if ftype == "corr":
            x, y = cols
            data = df[[x, y]].dropna()
            if len(data) > MAX_SCATTER_POINTS:
                data = data.sample(MAX_SCATTER_POINTS, random_state=42)
            charts.append({
                "chart": "scatter",
                "x": x,
                "y": y,
                "data": [
                    {"x": _safe(r[x]), "y": _safe(r[y])}
                    for _, r in data.iterrows()
                    if _safe(r[x]) is not None and _safe(r[y]) is not None
                ],
                "title": f"Correlation: {x} vs {y} (r={f['val']:.2f})",
            })

        elif ftype == "group_mean":
            cat, num = cols
            agg = df.groupby(cat)[num].mean().reset_index()
            agg.columns = ["label", "value"]
            charts.append({
                "chart": "bar",
                "data": [
                    {"label": str(r["label"]), "value": _safe(r["value"])}
                    for _, r in agg.iterrows()
                    if _safe(r["value"]) is not None
                ],
                "title": f"Average {num} by {cat}",
            })

        elif ftype == "time_series":
            dt, num = cols
            try:
                tmp = df[[dt, num]].dropna().copy()
                tmp[dt] = pd.to_datetime(tmp[dt])
                tmp = tmp.set_index(dt).resample("D")[num].mean().reset_index()
                tmp[dt] = tmp[dt].dt.strftime("%Y-%m-%d")
                if len(tmp) > 500:
                    step = len(tmp) // 500
                    tmp = tmp.iloc[::step]
                charts.append({
                    "chart": "line",
                    "x": dt,
                    "y": num,
                    "data": [
                        {"x": str(r[dt]), "y": _safe(r[num])}
                        for _, r in tmp.iterrows()
                        if _safe(r[num]) is not None
                    ],
                    "title": f"{num} over Time",
                })
            except Exception:
                pass

        elif ftype == "dist":
            num = cols[0]
            counts, _ = pd.cut(df[num].dropna(), bins=10, retbins=True)
            hist = counts.value_counts(sort=False)
            charts.append({
                "chart": "histogram",
                "data": [{"bin": str(iv), "count": int(c)} for iv, c in zip(hist.index, hist.values)],
                "title": f"Distribution of {num}",
            })

        elif ftype == "val_counts":
            cat = cols[0]
            vc = df[cat].value_counts().head(10).reset_index()
            vc.columns = ["label", "value"]
            charts.append({
                "chart": "bar",
                "data": [{"label": str(r["label"]), "value": int(r["value"])} for _, r in vc.iterrows()],
                "title": f"Distribution of {cat}",
            })

    return charts


"""
LLM SUMMARY AND INSIGHTS
"""

def build_llm_summary(df, findings, top_num, top_cat) -> str:
    lines = [
        f"Dataset: {len(df)} rows, {len(df.columns)} columns.",
        f"Numeric columns: {', '.join(top_num)}",
        f"Categorical columns: {', '.join(top_cat)}",
        "",
        "Findings:",
    ]
    for f in findings:
        ftype, cols = f['type'], f['cols']
        if ftype == 'corr':
            d = 'positive' if (f['val'] or 0) > 0 else 'negative'
            lines.append(f"- '{cols[0]}' and '{cols[1]}' have a {d} correlation of {f['val']:.2f}")
        elif ftype == 'group_mean':
            cat, num = cols
            m = {k: v for k, v in (f['val'] or {}).items() if v is not None}
            if m:
                hi = max(m, key=m.__getitem__)
                lo = min(m, key=m.__getitem__)
                lines.append(
                    f"- '{cat}' strongly affects '{num}': '{hi}' averages {m[hi]:.2f}, '{lo}' averages {m[lo]:.2f}"
                )
        elif ftype == 'time_series':
            lines.append(f"- '{cols[1]}' has a time series relationship with '{cols[0]}'")
        elif ftype == 'dist':
            col = cols[0]
            skew = 'right' if df[col].skew() > 0 else 'left'
            lines.append(
                f"- '{col}': mean={df[col].mean():.2f}, median={df[col].median():.2f}, {skew}-skewed"
            )
        elif ftype == 'val_counts':
            col = cols[0]
            vc = df[col].value_counts()
            if len(vc):
                pct = vc.iloc[0] / vc.sum() * 100
                lines.append(f"- '{col}': most common value is '{vc.index[0]}' ({pct:.1f}% of rows)")
    return "\n".join(lines)


def generate_insights(summary: str) -> list[str]:
    # Generate insights using the LLM.
    client = OpenAI(api_key=os.environ.get('OPENAI_API_KEY'))
    resp = client.chat.completions.create(
        model="gpt-4.1-nano",
        max_tokens=500,
        messages=[
            {
                "role": "system",
                "content": " ".join([
                    "You are a data analyst writing for a non-technical business user.",
                    "Given a summary of findings from a dataset, write up to 4 short insights.",
                    "Each insight is one sentence. Use plain English, no jargon.",
                    "Be specific — use the numbers from the findings.",
                    "Format: a numbered list, nothing else.",
                    "Always use numbers or percentages to be precise, do not provide vague statements like 'most' or 'many'.",
                ]),
            },
            {"role": "user", "content": summary},
        ],
    )
    text = resp.choices[0].message.content or ""
    return [re.sub(r"^\d+[\.\)]\s*", "", l) for l in text.strip().split("\n") if l.strip()]

"""
MAIN ANALYSIS FUNCTION
"""

def analyse(content: bytes, filename: str) -> dict[str, Any]:
    # Load and clean the data.
    df_raw = load(content, filename)
    original_shape = df_raw.shape

    df = clean(df_raw)
    df = convert_types(df)

    # Score and select top features.
    top_num, top_cat = score_columns(df)
    if not top_num:
        raise ValueError("No numeric columns found. Upload a dataset with at least one numeric column.")

    # Find relationships, build charts, and generate summary.
    findings = find_relationships(df, top_num, top_cat)
    charts = build_chart_data(df, findings)
    summary = build_llm_summary(df, findings, top_num, top_cat)

    # Generate LLM insights.
    try:
        insights = generate_insights(summary)
    except Exception as exc:
        insights = [f"AI insights unavailable: {exc}"]

    return {
        "stats": {
            "rows": int(df.shape[0]),
            "cols": int(df.shape[1]),
            "original_rows": int(original_shape[0]),
            "original_cols": int(original_shape[1]),
        },
        "columns": [
            {"name": col, "type": str(df[col].dtype), "nulls": int(df[col].isna().sum())}
            for col in df.columns
        ],
        "charts": charts,
        "insights": insights,
    }
