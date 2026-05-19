# CSV Dashboard MVP

**Deutsche Telekom Case Study**

**Author:** Bora Boyacioglu (boraboyacioglu@icloud.com)

Upload any tabular file and get a dashboard with charts and LLM-written insights.

## Setup

```bash
git clone https://github.com/boraboyacioglu-itu/case_study_mvp_telekom && cd case_study_mvp_telekom
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -r requirements.txt
echo "OPENAI_API_KEY=sk-..." > .env
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

Open [http://localhost:8000](http://localhost:8000).

## Input Formats

Any separated file format (like CSV), and Excel (`.xlsx`, `.xls`).

## Pipeline

1. **Clean:** drop empty rows, duplicates, and ID-like columns.
2. **Type Inference:** detect numeric, datetime, and string columns.
3. **Column Scoring:** rank numeric columns by variance/skewness/kurtosis and categorical by cardinality/spread
4. **Relationship Finding:** correlations, group-mean differences, time-series pairs, (as well as distribution)
5. **LLM Call:** 3 times `gpt-4.1-nano` calls for:
    * Chart column names *(temp=0)*
    * Basic insights
    * Extra explanations (on click)

The LLM doesn't see the raw data.

## Design Choices

- **Deterministic Pipeline (First):** analysis is deterministic, and won't change in separate runs (with the same data). LLM is used only for natural language.
- **gpt-4.1-nano:** sufficient for these already structured findings with minimal cost.
- **LLM Call Fallbacks:** the app returns charts and stats even if every LLM call fails.

## Limitations

- No auth, rate limiting, or file-size enforcement.
- A local model would be required for sensitive data.
- No relational or multi-table support.

## Future Work

- **Self hosted LLM** for data privacy, as well as zero cost. Even a local-running tiny model would work, like `deepseek-r1:1.5b`.