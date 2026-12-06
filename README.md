# Panelify: Local Comic/Manga Panel Upscaler & HITL Cropper

A local, offline-first desktop web application for extracting and upscaling comic and manga panels up to 12K resolution on Windows 11 hardware with Intel Iris Xe graphics (using Vulkan tiled execution to stay within 16GB shared RAM).

---

## Architecture & Workflow

1. **Upload & Auto-Detection**:
   - Accepts PNG, JPG, or WEBP comic/manga pages.
   - Generates a fast, compressed preview in `workspace/previews/{job_id}.jpg`.
   - Runs OpenCV contour and gutter analysis in `backend/detector.py` to auto-detect panel bounding boxes in normalized `[0.0, 1.0]` coordinates.
2. **Human-in-the-Loop (HITL) Editor**:
   - `PanelCanvas.tsx` renders the preview with overlaid bounding boxes.
   - Converts pointer coordinates relative to the rendered image's `getBoundingClientRect()`, ensuring normalized coordinates stay accurate regardless of window resizing.
   - Supports dragging boxes, 8-handle resizing for character pop-outs or trimming margins, drag-drawing new boxes, `Ctrl+Z` undo, and `Delete` key shortcuts.
3. **Crop-First Adaptive Upscaling**:
   - `ExportBar.tsx` lets you choose a **Target Quality** preset (`1080p Native`, `1440p Crisp`, or `4K Archival`) and denoise level (`0–3`).
   - Backend crops each panel first with `16px` padding, calculates the minimum power-of-2 scale factor (`1x`, `2x`, `4x`, or `8x`) needed to hit the target resolution, and upscales each panel individually via `waifu2x-ncnn-vulkan.exe` (tiled mode `-t 256` for Intel Iris Xe / 16GB RAM).
   - Shaves off the scaled padding to eliminate edge artifacts and saves lossless PNGs to `workspace/exports/{job_id}/`.
   - Includes automatic high-quality Pillow Lanczos fallback if the `waifu2x` binary is not present in `backend/bin/`.
4. **Export Gallery**:
   - `ExportGallery.tsx` displays high-res panel cards with dimensions, file sizes, individual downloads, and a batch "Download All" button.

---

## Prerequisites
- **OS**: Windows 10/11
- **Python**: 3.11+ (Python 3.13 tested)
- **Node.js**: v20+ / v22+

---

## Quickstart

### 1. Start the Backend API (FastAPI)
From the project root:
```powershell
backend\.venv\Scripts\python -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```
The backend will be available at `http://127.0.0.1:8000` (API docs at `http://127.0.0.1:8000/docs`).

### 2. Start the Frontend (Next.js)
In a separate terminal:
```powershell
cd frontend
npm run dev
```
Open `http://localhost:3000` in your browser.

---

## Placing waifu2x-ncnn-vulkan (Optional for AI Upscaling)
To enable native Vulkan GPU acceleration via Intel Iris Xe:
1. Download the Windows release of `waifu2x-ncnn-vulkan` (e.g. from the official GitHub releases).
2. Extract the files into `backend/bin/`:
   ```text
   backend/bin/
   ├── waifu2x-ncnn-vulkan.exe
   ├── models-cunet/
   └── (other DLLs and model directories)
   ```
*If not present, Panelify will automatically use high-quality Lanczos resampling.*

---

## Running Verification Tests
To test the backend detection and async upscaling pipelines:
```powershell
backend\.venv\Scripts\python -u backend\test_phase2.py
backend\.venv\Scripts\python -u backend\test_phase4.py
```
