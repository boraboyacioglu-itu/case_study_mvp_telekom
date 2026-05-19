# FastAPI backend

from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from analysis import analyse
from pipeline.llm import generate_explanation


class ExplainRequest(BaseModel):
    type: str       # "insight" or "chart"
    content: str    # the insight text or chart title
    context: str    # the dataset summary

app = FastAPI(title="DataLens")
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def index():
    return Path("static/index.html").read_text()


@app.post("/api/analyse")
async def analyse_endpoint(
    file: UploadFile = File(...),
    n_num: int = Form(5),
    n_cat: int = Form(3),
    thr_num: float = Form(0.15),
    thr_cat: float = Form(0.25),
    n_findings: int = Form(6),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided.")

    content = await file.read()
    config = {"n_num": n_num, "n_cat": n_cat, "thr_num": thr_num, "thr_cat": thr_cat, "n_findings": n_findings}
    try:
        result = analyse(content, file.filename, config=config)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Exception: {exc}")

    return result


@app.post("/api/explain")
async def explain_endpoint(req: ExplainRequest):
    try:
        explanation = generate_explanation(req.type, req.content, req.context)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return {"explanation": explanation}
