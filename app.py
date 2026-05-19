# FastAPI backend

from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from analysis import analyse

app = FastAPI(title="DataLens")
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def index():
    return Path("static/index.html").read_text()


@app.post("/api/analyse")
async def analyse_endpoint(file: UploadFile = File(...)):
    
    # Check if upload dialog succesfull.
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided.")

    content = await file.read()
    try:
        result = analyse(content, file.filename)
    
    # Handle known errors.
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Exception: {exc}")

    return result
