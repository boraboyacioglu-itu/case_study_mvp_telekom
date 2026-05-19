import pandas as pd

from pipeline.features import _safe

MAX_SCATTER_POINTS = 2000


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
