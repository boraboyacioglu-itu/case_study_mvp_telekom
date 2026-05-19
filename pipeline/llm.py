import os
import re

import pandas as pd
from openai import OpenAI


def _client() -> OpenAI:
    return OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))


def build_llm_summary(df: pd.DataFrame, findings: list[dict], top_num: list[str], top_cat: list[str]) -> str:
    lines = [
        f"Dataset: {len(df)} rows, {len(df.columns)} columns.",
        f"Numeric columns: {', '.join(top_num)}",
        f"Categorical columns: {', '.join(top_cat)}",
        "",
        "Findings:",
    ]
    for f in findings:
        ftype, cols = f["type"], f["cols"]
        if ftype == "corr":
            d = "positive" if (f["val"] or 0) > 0 else "negative"
            lines.append(f"- '{cols[0]}' and '{cols[1]}' have a {d} correlation of {f['val']:.2f}")
        elif ftype == "group_mean":
            cat, num = cols
            m = {k: v for k, v in (f["val"] or {}).items() if v is not None}
            if m:
                hi = max(m, key=m.__getitem__)
                lo = min(m, key=m.__getitem__)
                lines.append(
                    f"- '{cat}' strongly affects '{num}': '{hi}' averages {m[hi]:.2f}, '{lo}' averages {m[lo]:.2f}"
                )
        elif ftype == "time_series":
            lines.append(f"- '{cols[1]}' has a time series relationship with '{cols[0]}'")
        elif ftype == "dist":
            col = cols[0]
            skew = "right" if df[col].skew() > 0 else "left"
            lines.append(
                f"- '{col}': mean={df[col].mean():.2f}, median={df[col].median():.2f}, {skew}-skewed"
            )
        elif ftype == "val_counts":
            col = cols[0]
            vc = df[col].value_counts()
            if len(vc):
                pct = vc.iloc[0] / vc.sum() * 100
                lines.append(f"- '{col}': most common value is '{vc.index[0]}' ({pct:.1f}% of rows)")
    return "\n".join(lines)


def _fallback_name(col: str) -> str:
    return re.sub(r"[_\-]+", " ", col).strip().title()


def rename_columns(columns: list[str]) -> dict[str, str]:
    if not columns:
        return {}

    col_list = "\n".join(f"- {c}" for c in columns)
    try:
        resp = _client().chat.completions.create(
            model="gpt-4.1-nano",
            max_tokens=len(columns) * 15,
            temperature=0,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You rename dataset column names to plain English labels.\n"
                        "Rules:\n"
                        "1. One line per column, format exactly: original_name -> New Label\n"
                        "2. Title case, 1–4 words.\n"
                        "3. If the meaning is unclear, just clean up the original (remove underscores, capitalise).\n"
                        "4. No extra text, no explanations — mapping lines only."
                    ),
                },
                {"role": "user", "content": col_list},
            ],
        )
    except Exception:
        return {col: _fallback_name(col) for col in columns}

    result: dict[str, str] = {}
    for line in (resp.choices[0].message.content or "").splitlines():
        if "->" not in line:
            continue
        orig, _, label = line.partition("->")
        orig = orig.strip().lstrip("- ")
        label = label.strip()
        if orig in columns and label:
            result[orig] = label

    for col in columns:
        if col not in result:
            result[col] = _fallback_name(col)

    return result


def generate_insights(summary: str) -> list[str]:
    resp = _client().chat.completions.create(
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

    lines = [l.strip() for l in text.strip().split("\n") if l.strip()]
    if len(lines) <= 1:
        lines = [l.strip() for l in re.split(r"(?<!\d)\b\d+[\.\)]\s+", text.strip()) if l.strip()]

    return [re.sub(r"^\d+[\.\)]\s*", "", l) for l in lines if l]


def generate_explanation(item_type: str, content: str, context: str) -> str:
    if item_type == "insight":
        system = (
            "You are a data analyst writing for a non-technical reader. "
            "Given a dataset summary and a specific insight, write 2–3 short paragraphs. "
            "Explain what drives this pattern, what it likely means in practice, "
            "and what follow-up question it raises. Plain prose, no bullet points, no jargon."
        )
        user = f"Dataset summary:\n{context}\n\nInsight:\n{content}"
    else:
        system = (
            "You are a data analyst writing for a non-technical reader. "
            "Given a dataset summary and a chart title, write 2–3 short paragraphs. "
            "Describe what the chart likely shows, highlight the key pattern, "
            "and explain what it means. Plain prose, no bullet points, no jargon."
        )
        user = f"Dataset summary:\n{context}\n\nChart:\n{content}"

    resp = _client().chat.completions.create(
        model="gpt-4.1-nano",
        max_tokens=400,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return resp.choices[0].message.content or ""
