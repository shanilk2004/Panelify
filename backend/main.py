import os
import uuid
import shutil
import logging
from typing import List, Dict, Any, Optional, Literal
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image

from detector import detect_panels
from slicer import crop_panel_with_padding, trim_padding_and_save
from upscaler import calculate_adaptive_scale, upscale_panel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("panelify")

app = FastAPI(title="Panelify API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

WORKSPACE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "workspace"))
UPLOADS_DIR = os.path.join(WORKSPACE_DIR, "uploads")
PREVIEWS_DIR = os.path.join(WORKSPACE_DIR, "previews")
EXPORTS_DIR = os.path.join(WORKSPACE_DIR, "exports")

os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(PREVIEWS_DIR, exist_ok=True)
os.makedirs(EXPORTS_DIR, exist_ok=True)

app.mount("/workspace", StaticFiles(directory=WORKSPACE_DIR), name="workspace")

# In-memory job state tracker
job_store: Dict[str, Dict[str, Any]] = {}

class NormalizedBox(BaseModel):
    id: str
    x: float
    y: float
    width: float
    height: float

class UploadResponse(BaseModel):
    job_id: str
    preview_url: str
    original_width: int
    original_height: int
    boxes: List[NormalizedBox]

class ProcessRequest(BaseModel):
    job_id: str
    boxes: List[NormalizedBox]
    quality_preset: Literal["1080p", "1440p", "4k"] = "1440p"

class ProcessResponse(BaseModel):
    job_id: str
    status: str

class ExportedPanelItem(BaseModel):
    panel_index: int
    id: str
    filename: str = ""
    width: int
    height: int
    url: str
    file_size: int

class StatusResponse(BaseModel):
    job_id: str
    status: str
    progress: int
    message: Optional[str] = None
    output_files: List[Dict[str, Any]] = []
    error: Optional[str] = None

@app.get("/api/health")
def health_check():
    return {"status": "ok", "app": "Panelify Backend"}

@app.post("/api/upload", response_model=UploadResponse)
async def upload_image(file: UploadFile = File(...)):
    filename = file.filename or "image.png"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in [".png", ".jpg", ".jpeg", ".webp"]:
        raise HTTPException(status_code=400, detail="Unsupported file format. Please upload PNG, JPG, or WEBP.")

    job_id = str(uuid.uuid4())
    saved_filename = f"{job_id}{ext}"
    upload_path = os.path.join(UPLOADS_DIR, saved_filename)

    with open(upload_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    try:
        with Image.open(upload_path) as img:
            orig_w, orig_h = img.size

            preview_max_dim = 1200
            if orig_w > preview_max_dim or orig_h > preview_max_dim:
                scale = preview_max_dim / max(orig_w, orig_h)
                preview_w = int(orig_w * scale)
                preview_h = int(orig_h * scale)
                preview_img = img.resize((preview_w, preview_h), Image.Resampling.LANCZOS)
            else:
                preview_img = img.copy()

            preview_filename = f"{job_id}.jpg"
            preview_path = os.path.join(PREVIEWS_DIR, preview_filename)
            preview_img.convert("RGB").save(preview_path, "JPEG", quality=85, optimize=True)

    except Exception as e:
        if os.path.exists(upload_path):
            os.remove(upload_path)
        raise HTTPException(status_code=500, detail=f"Image processing failed: {str(e)}")

    try:
        boxes = detect_panels(upload_path)
    except Exception as e:
        logger.warning(f"Detection fallback: {e}")
        boxes = [{
            "id": str(uuid.uuid4()),
            "x": 0.05,
            "y": 0.05,
            "width": 0.90,
            "height": 0.90
        }]

    preview_url = f"/workspace/previews/{preview_filename}"

    return UploadResponse(
        job_id=job_id,
        preview_url=preview_url,
        original_width=orig_w,
        original_height=orig_h,
        boxes=boxes
    )

def run_crop_first_upscale_job(
    job_id: str,
    input_path: str,
    boxes: List[Dict[str, Any]],
    quality_preset: str
):
    """
    Background task: Crop-first adaptive per-panel upscaling workflow:
    1. For each panel, crop with 16px padding.
    2. Determine adaptive scale factor (1x, 2x, 4x, 8x).
    3. Upscale panel with waifu2x (or Lanczos fallback).
    4. Shave off padding * scale and save final panel.
    5. Update progress after each panel finishes.
    """
    try:
        total_panels = len(boxes)
        job_store[job_id] = {
            "status": "processing",
            "progress": 5,
            "message": f"Starting crop-first pipeline for {total_panels} panels...",
            "output_files": [],
            "error": None
        }

        job_export_dir = os.path.join(EXPORTS_DIR, job_id)
        os.makedirs(job_export_dir, exist_ok=True)

        temp_dir = os.path.join(job_export_dir, "_temp")
        os.makedirs(temp_dir, exist_ok=True)

        output_results = []

        def on_upscaler_progress(status_val: str, pct: int, msg: str):
            if job_id in job_store:
                job_store[job_id]["status"] = status_val
                job_store[job_id]["progress"] = pct
                job_store[job_id]["message"] = msg

        for idx, box in enumerate(boxes, start=1):
            panel_id = box.get("id", f"panel-{idx}")
            filename = f"panel_{idx:02d}.png"
            final_path = os.path.join(job_export_dir, filename)

            # 1. Crop first with 16px padding
            cropped_img, padding, (unpadded_w, unpadded_h) = crop_panel_with_padding(
                image_path=input_path,
                box=box,
                padding=16
            )

            padded_crop_path = os.path.join(temp_dir, f"crop_{idx:02d}_padded.png")
            cropped_img.save(padded_crop_path, "PNG")

            # 2. Calculate adaptive scale
            scale = calculate_adaptive_scale(unpadded_w, unpadded_h, preset=quality_preset)
            logger.info(f"Panel #{idx} ({unpadded_w}x{unpadded_h}): adaptive scale={scale}x for preset '{quality_preset}'")

            # 3. Upscale padded crop
            upscaled_padded_path = os.path.join(temp_dir, f"crop_{idx:02d}_upscaled.png")
            upscale_panel(
                input_path=padded_crop_path,
                output_path=upscaled_padded_path,
                scale_factor=scale,
                tile_size=256,
                progress_callback=on_upscaler_progress
            )

            # 4. Trim padding * scale and save final
            final_w, final_h = trim_padding_and_save(
                upscaled_image_path=upscaled_padded_path,
                output_path=final_path,
                padding=padding,
                scale=scale
            )

            # Clean temporary files for this panel
            for temp_f in [padded_crop_path, upscaled_padded_path]:
                if os.path.exists(temp_f):
                    try:
                        os.remove(temp_f)
                    except Exception:
                        pass

            output_results.append({
                "panel_index": idx,
                "id": panel_id,
                "filename": filename,
                "width": final_w,
                "height": final_h,
                "file_path": final_path,
                "file_size": os.path.getsize(final_path),
                "url": f"/workspace/exports/{job_id}/{filename}"
            })

            # 5. Update progress after each panel finishes
            progress_pct = int(round((idx / total_panels) * 100))
            job_store[job_id]["status"] = "processing"
            job_store[job_id]["progress"] = progress_pct
            job_store[job_id]["message"] = f"Processed panel {idx}/{total_panels} ({final_w}x{final_h}px, {scale}x)"
            job_store[job_id]["output_files"] = list(output_results)

        # Cleanup temp directory
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except Exception:
            pass

        # Mark completed
        job_store[job_id] = {
            "status": "completed",
            "progress": 100,
            "message": f"Successfully processed {len(output_results)} panels with preset '{quality_preset}'!",
            "output_files": output_results,
            "error": None
        }
        logger.info(f"Job {job_id} successfully completed {len(output_results)} panels.")

    except Exception as e:
        logger.exception(f"Job {job_id} failed: {e}")
        job_store[job_id] = {
            "status": "failed",
            "progress": 0,
            "message": "Processing failed.",
            "output_files": [],
            "error": str(e)
        }

@app.post("/api/process", response_model=ProcessResponse)
async def process_page(req: ProcessRequest, background_tasks: BackgroundTasks):
    job_id = req.job_id

    matching = [f for f in os.listdir(UPLOADS_DIR) if f.startswith(job_id)]
    if not matching:
        raise HTTPException(status_code=404, detail=f"Job ID {job_id} original image not found.")

    input_path = os.path.join(UPLOADS_DIR, matching[0])

    if not req.boxes:
        raise HTTPException(status_code=400, detail="At least one bounding box is required.")

    boxes_data = [b.model_dump() for b in req.boxes]

    job_store[job_id] = {
        "status": "processing",
        "progress": 1,
        "message": f"Queueing crop-first processing ({req.quality_preset})...",
        "output_files": [],
        "error": None
    }

    background_tasks.add_task(
        run_crop_first_upscale_job,
        job_id=job_id,
        input_path=input_path,
        boxes=boxes_data,
        quality_preset=req.quality_preset
    )

    return ProcessResponse(job_id=job_id, status="processing")

@app.get("/api/status/{job_id}", response_model=StatusResponse)
async def get_job_status(job_id: str):
    if job_id not in job_store:
        job_export_dir = os.path.join(EXPORTS_DIR, job_id)
        if os.path.isdir(job_export_dir):
            files = [f for f in os.listdir(job_export_dir) if f.startswith("panel_") and f.endswith(".png")]
            if files:
                output_files = [
                    {
                        "panel_index": idx,
                        "id": f"panel-{idx}",
                        "filename": f,
                        "url": f"/workspace/exports/{job_id}/{f}",
                        "width": 0,
                        "height": 0,
                        "file_size": os.path.getsize(os.path.join(job_export_dir, f))
                    }
                    for idx, f in enumerate(files, start=1)
                ]
                return StatusResponse(
                    job_id=job_id,
                    status="completed",
                    progress=100,
                    output_files=output_files
                )
        raise HTTPException(status_code=404, detail="Job not found.")

    data = job_store[job_id]
    return StatusResponse(
        job_id=job_id,
        status=data["status"],
        progress=data.get("progress", 0),
        message=data.get("message"),
        output_files=data.get("output_files", []),
        error=data.get("error")
    )
