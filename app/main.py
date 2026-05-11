"""
FastAPI backend for the ECW STAC Metadata Generator.

Serves the static frontend and exposes API endpoints for:
- Uploading ECW files and generating STAC metadata
- Processing ECW files from a server-side folder
- Downloading generated STAC items (individually or as ZIP)
"""

import json
import os
import shutil
import uuid
import zipfile
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .stac_processor import StacConfig, create_stac_item, process_folder

# ---------------------------------------------------------------------------
# App setup
# ---------------------------------------------------------------------------

app = FastAPI(title="ECW STAC Metadata Generator", version="2.0.0")

BASE_DIR = Path(__file__).resolve().parent.parent
JOBS_DIR = BASE_DIR / "jobs"
UPLOADS_DIR = BASE_DIR / "uploads"

JOBS_DIR.mkdir(exist_ok=True)
UPLOADS_DIR.mkdir(exist_ok=True)

# Serve static files (frontend)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class GenerateRequest(BaseModel):
    """Request body for folder-based generation."""

    input_folder: str
    collection_id: str = "sentinel-2-rgb-tiles"
    acquisition_date: str = ""
    start_date: str = ""
    end_date: str = ""
    platform: str = "sentinel-2a"
    constellation: str = "sentinel-2"
    mission: str = "S2"
    instruments: list[str] = ["MSI"]
    cloud_cover: float = 0.0
    gsd: str = ""
    description: str = "Sentinel-2 orthorectified RGB image"
    product_level: str = "L1C"
    sat_id: str = ""
    rd_type: str = "rgb"
    providers: list[dict] = []


class JobStatus(BaseModel):
    job_id: str
    status: str  # "completed" | "failed"
    items: list[str] = []
    logs: list[str] = []


# ---------------------------------------------------------------------------
# In-memory job store (simple; replace with DB for production)
# ---------------------------------------------------------------------------

_jobs: dict[str, JobStatus] = {}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
async def index():
    """Serve the main HTML page."""
    return FileResponse(str(BASE_DIR / "static" / "index.html"))


@app.post("/api/generate", response_model=JobStatus)
async def generate_from_folder(req: GenerateRequest):
    """Generate STAC items from a server-side folder of ECW files."""
    job_id = str(uuid.uuid4())[:8]
    output_folder = str(JOBS_DIR / job_id)

    config = StacConfig(
        collection_id=req.collection_id,
        acquisition_date=req.acquisition_date,
        start_date=req.start_date,
        end_date=req.end_date,
        platform=req.platform,
        constellation=req.constellation,
        mission=req.mission,
        instruments=req.instruments,
        cloud_cover=req.cloud_cover,
        gsd=req.gsd,
        description=req.description,
        product_level=req.product_level,
        sat_id=req.sat_id,
        rd_type=req.rd_type,
        providers=req.providers,
    )

    logs: list[str] = []

    try:
        item_ids = process_folder(
            input_folder=req.input_folder,
            output_folder=output_folder,
            config=config,
            on_progress=lambda msg: logs.append(msg),
        )
        status = "completed"
    except Exception as e:
        logs.append(f"ERROR: {e}")
        item_ids = []
        status = "failed"

    job = JobStatus(job_id=job_id, status=status, items=item_ids, logs=logs)
    _jobs[job_id] = job
    return job


@app.post("/api/generate-upload", response_model=JobStatus)
async def generate_from_upload(
    files: list[UploadFile] = File(...),
    collection_id: str = Form("sentinel-2-rgb-tiles"),
    acquisition_date: str = Form(""),
    start_date: str = Form(""),
    end_date: str = Form(""),
    platform: str = Form("sentinel-2a"),
    constellation: str = Form("sentinel-2"),
    mission: str = Form("S2"),
    instruments: str = Form("MSI"),
    cloud_cover: float = Form(0.0),
    gsd: str = Form(""),
    description: str = Form("Sentinel-2 orthorectified RGB image"),
    product_level: str = Form("L1C"),
    sat_id: str = Form(""),
    rd_type: str = Form("rgb"),
    providers_json: str = Form("[]"),
):
    """Generate STAC items from uploaded ECW files."""
    job_id = str(uuid.uuid4())[:8]
    upload_dir = UPLOADS_DIR / job_id
    upload_dir.mkdir(parents=True, exist_ok=True)
    output_folder = str(JOBS_DIR / job_id)

    # Save uploaded files
    for f in files:
        if not f.filename:
            continue
        dest = upload_dir / f.filename
        with open(dest, "wb") as buf:
            shutil.copyfileobj(f.file, buf)

    # Parse instruments and providers
    instruments_list = [x.strip() for x in instruments.split(",") if x.strip()]
    try:
        providers_list = json.loads(providers_json)
    except json.JSONDecodeError:
        providers_list = []

    config = StacConfig(
        collection_id=collection_id,
        acquisition_date=acquisition_date,
        start_date=start_date,
        end_date=end_date,
        platform=platform,
        constellation=constellation,
        mission=mission,
        instruments=instruments_list,
        cloud_cover=cloud_cover,
        gsd=gsd,
        description=description,
        product_level=product_level,
        sat_id=sat_id,
        rd_type=rd_type,
        providers=providers_list,
    )

    logs: list[str] = []

    try:
        item_ids = process_folder(
            input_folder=str(upload_dir),
            output_folder=output_folder,
            config=config,
            on_progress=lambda msg: logs.append(msg),
        )
        status = "completed"
    except Exception as e:
        logs.append(f"ERROR: {e}")
        item_ids = []
        status = "failed"

    job = JobStatus(job_id=job_id, status=status, items=item_ids, logs=logs)
    _jobs[job_id] = job
    return job


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str):
    """Get job status and results."""
    if job_id in _jobs:
        return _jobs[job_id]

    job_dir = JOBS_DIR / job_id
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail="Job not found")

    items = [f.stem for f in job_dir.glob("*.json")]
    return JobStatus(job_id=job_id, status="completed", items=items, logs=[])


@app.get("/api/jobs/{job_id}/items/{item_id}")
async def get_item(job_id: str, item_id: str):
    """Get a single STAC item JSON."""
    item_path = JOBS_DIR / job_id / f"{item_id}.json"
    if not item_path.exists():
        raise HTTPException(status_code=404, detail="Item not found")

    with open(item_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return JSONResponse(content=data)


@app.get("/api/jobs/{job_id}/download")
async def download_job(job_id: str):
    """Download all STAC items for a job as a ZIP file."""
    job_dir = JOBS_DIR / job_id
    if not job_dir.exists():
        raise HTTPException(status_code=404, detail="Job not found")

    zip_path = JOBS_DIR / f"{job_id}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for json_file in job_dir.glob("*.json"):
            zf.write(json_file, json_file.name)

    return FileResponse(
        path=str(zip_path),
        media_type="application/zip",
        filename=f"stac-items-{job_id}.zip",
    )


# ---------------------------------------------------------------------------
# Preview endpoint (no GDAL needed — just builds JSON from user metadata)
# ---------------------------------------------------------------------------


@app.post("/api/preview")
async def preview_item(req: GenerateRequest):
    """
    Generate a preview STAC item with placeholder geometry.
    Useful for checking JSON structure without actual ECW files.
    """
    item_id = "preview-item"

    stac_item = {
        "type": "Feature",
        "stac_version": "1.0.0",
        "stac_extensions": [
            "https://stac-extensions.github.io/eo/v1.1.0/schema.json",
            "https://stac-extensions.github.io/projection/v1.0.0/schema.json",
            "https://stac-extensions.github.io/raster/v1.1.0/schema.json",
        ],
        "id": item_id,
        "collection": req.collection_id,
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]],
        },
        "bbox": [0, 0, 1, 1],
        "properties": {
            "datetime": req.acquisition_date,
            "start_datetime": req.start_date,
            "end_datetime": req.end_date,
            "platform": req.platform,
            "constellation": req.constellation,
            "mission": req.mission,
            "instruments": req.instruments,
            "eo:cloud_cover": req.cloud_cover,
            "gsd": req.gsd or None,
            "proj:epsg": None,
            "title": item_id,
            "description": req.description,
            "rd:product_level": req.product_level,
            "rd:sat_id": req.sat_id,
            "rd:type": req.rd_type,
            "providers": req.providers,
        },
        "assets": {
            "ecw": {
                "href": "./preview-item.ecw",
                "type": "image/x-ecw",
                "roles": ["data"],
                "eo:bands": [
                    {"name": "red", "common_name": "red"},
                    {"name": "green", "common_name": "green"},
                    {"name": "blue", "common_name": "blue"},
                ],
                "raster:bands": [],
            }
        },
        "links": [
            {"rel": "self", "href": f"./{item_id}.json", "type": "application/geo+json"},
            {"rel": "collection", "href": "./collection.json", "type": "application/json"},
            {"rel": "root", "href": "./catalog.json", "type": "application/json"},
        ],
    }

    return JSONResponse(content=stac_item)
