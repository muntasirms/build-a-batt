import os
import uuid
import shutil
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from buildabatt.geometry_exceptions import GeometryStepError
from buildabatt.parameter_info import load_presets, load_recipes, parameter_schema
from buildabatt.parameters import CellParameters
from buildabatt.pipeline import check, generate

app = FastAPI(title="Build a Batt API")

@app.exception_handler(GeometryStepError)
async def geometry_step_exception_handler(request: Request, exc: GeometryStepError):
    return JSONResponse(
        status_code=422,
        content={
            "status": "geometry_generation_failed",
            "error": exc.to_dict(),
            "warnings": [w.to_dict() for w in exc.warnings],
        },
    )
app.mount("/static", StaticFiles(directory="app/static"), name="static")

# Mount MkDocs build output
if os.path.exists("site"):
    app.mount("/docs", StaticFiles(directory="site", html=True), name="docs")

# uvicorn app.main:app --reload

# ── UI data: one source for the webapp form, the presets and the docs ──────────

@app.get("/api/schema")
async def api_schema():
    """Parameter metadata (labels, units, groups, help, visibility) merged with types and defaults."""
    return parameter_schema()

@app.get("/api/presets")
async def api_presets():
    return load_presets()

@app.get("/api/recipes")
async def api_recipes():
    return load_recipes()

@app.post("/wireframe")
async def wireframe_layout(params: CellParameters):
    result = check(params)
    layout = result.layout
    layout["warnings"] = [w.to_dict() for w in result.warnings]
    return layout

@app.post("/generate")
async def generate_cell(params: CellParameters):
    session_id = str(uuid.uuid4())
    temp_dir = f"/tmp/{session_id}"
    os.makedirs(temp_dir, exist_ok=True)

    # Design files go in "part design files" (the zip download); flat preview STLs
    # for the 3D viewer go in the session root.
    result = generate(params, f"{temp_dir}/part design files", viewer_dir=temp_dir)

    return {
        "status": "success",
        "session_id": session_id,
        "files": result.viewer_files,
        "warnings": [w.to_dict() for w in result.warnings],
    }

@app.get("/download/{session_id}/{filename}")
async def download_file(session_id: str, filename: str):
    file_path = f"/tmp/{session_id}/{filename}"
    if os.path.exists(file_path):
        return FileResponse(file_path)
    return {"error": "File not found"}

@app.get("/download-zip/{session_id}")
async def download_zip(session_id: str):
    dir_path = f"/tmp/{session_id}"
    if not os.path.exists(dir_path):
        return {"error": "Session directory not found"}
    
    zip_base_path = f"/tmp/{session_id}_build_a_batt"
    # Archive just the 'part design files' directory
    shutil.make_archive(zip_base_path, 'zip', dir_path, "part design files")
    return FileResponse(f"{zip_base_path}.zip", media_type="application/zip", filename="Build_a_Batt_Manufacturing_Files.zip")

@app.get("/")
async def root():
    return FileResponse("app/static/index.html")