import re

import pandas as pd


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.dropna(how="all", inplace=True)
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
