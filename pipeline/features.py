import math
from itertools import combinations

import pandas as pd

TOP_NUM = 5
TOP_CAT = 3
NUM_COEFF = [0.5, 0.3, 0.2]   # weights: variance, skewness, kurtosis
CAT_COEFF = [15, 0.6, 0.4]    # cardinality cap, spread weight, uniqueness weight
THR_NUM = 0.15                 # min absolute correlation to keep
THR_CAT = 0.25                 # min normalised group-mean spread to keep
N_FINDINGS = 6                 # max ranked findings before appending dist/val_counts


def _safe(x) -> float | None:
    """Float cast that maps NaN/Inf to None."""
    if x is None:
        return None
    try:
        f = float(x)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def score_columns(
    df: pd.DataFrame,
    n_num: int = TOP_NUM,
    n_cat: int = TOP_CAT,
) -> tuple[list[str], list[str]]:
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
        top_num = sorted(scores, key=scores.__getitem__, reverse=True)[:n_num]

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
        top_cat = sorted(scores, key=scores.__getitem__, reverse=True)[:n_cat]

    return top_num, top_cat


def find_relationships(
    df: pd.DataFrame,
    top_num: list[str],
    top_cat: list[str],
    thr_num: float = THR_NUM,
    thr_cat: float = THR_CAT,
    n_findings: int = N_FINDINGS,
) -> list[dict]:
    findings: list[dict] = []
    dt_cols = df.select_dtypes(include="datetime").columns.tolist()

    if len(top_num) >= 2:
        corr = df[top_num].corr()
        for a, b in combinations(top_num, 2):
            val = corr.loc[a, b]
            if abs(val) > thr_num:  # type: ignore
                findings.append({
                    "type": "corr",
                    "cols": [a, b],
                    "val": _safe(val),
                    "str": _safe(abs(val)),  # type: ignore
                })

    for cat in top_cat:
        for num in top_num:
            means = df.groupby(cat)[num].mean()
            spread = means.std()
            if not (spread > 0):
                continue
            spread_norm = spread / df[num].std()
            if spread_norm > thr_cat:
                findings.append({
                    "type": "group_mean",
                    "cols": [cat, num],
                    "val": {str(k): _safe(v) for k, v in means.items()},
                    "str": _safe(spread_norm),
                })

    for dt in dt_cols:
        for num in top_num:
            findings.append({"type": "time_series", "cols": [dt, num], "val": None, "str": 1.0})

    findings.sort(key=lambda f: f["str"] or 0, reverse=True)
    findings = findings[:n_findings]

    if top_num:
        findings.append({"type": "dist", "cols": [top_num[0]], "val": None, "str": 1.0})
    if top_cat:
        findings.append({"type": "val_counts", "cols": [top_cat[0]], "val": None, "str": 1.0})

    return findings
