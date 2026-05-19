from typing import Any
import io

import pandas as pd

from dotenv import load_dotenv
load_dotenv()

from pipeline.clean import clean, convert_types
from pipeline.features import score_columns, find_relationships
from pipeline.charts import build_chart_data
from pipeline.llm import build_llm_summary, rename_columns, generate_insights, _fallback_name


def load(content: bytes, filename: str) -> pd.DataFrame:
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext in ("xlsx", "xls"):
        return pd.read_excel(io.BytesIO(content))
    return pd.read_csv(io.BytesIO(content), sep=None, engine="python")


def analyse(content: bytes, filename: str, config: dict | None = None) -> dict[str, Any]:
    df_raw = load(content, filename)
    original_shape = df_raw.shape

    df = clean(df_raw)
    df = convert_types(df)

    cfg = config or {}
    kw_score = {k: cfg[k] for k in ("n_num", "n_cat") if k in cfg}
    top_num, top_cat = score_columns(df, **kw_score)
    if not top_num:
        raise ValueError("No numeric columns found. Upload a dataset with at least one numeric column.")

    kw_rel = {k: cfg[k] for k in ("thr_num", "thr_cat", "n_findings") if k in cfg}
    findings = find_relationships(df, top_num, top_cat, **kw_rel)
    charts = build_chart_data(df, findings)
    summary = build_llm_summary(df, findings, top_num, top_cat)

    try:
        insights = generate_insights(summary)
    except Exception as exc:
        insights = [f"AI insights unavailable: {exc}"]

    try:
        col_names = rename_columns(df.columns.tolist())
    except Exception:
        col_names = {col: _fallback_name(col) for col in df.columns}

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
        "col_names": col_names,
        "summary": summary,
    }
