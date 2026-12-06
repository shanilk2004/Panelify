import os
import sys
import time
import cv2
import numpy as np

print("[1/5] Starting test_phase4_crop_first.py...", flush=True)

from fastapi.testclient import TestClient
from main import app

def test_crop_first():
    print("[2/5] Creating synthetic test page...", flush=True)
    test_img = "test_crop_first_page.png"
    img = np.full((1200, 800, 3), 255, dtype=np.uint8)
    # Panel 1: 720x410 -> at 1440p target (1440 short or 2560 long), needs adaptive scale
    cv2.rectangle(img, (40, 40), (760, 450), (0, 0, 0), thickness=5)
    # Panel 2: 720x450
    cv2.rectangle(img, (40, 500), (760, 950), (0, 0, 0), thickness=5)
    cv2.imwrite(test_img, img)

    client = TestClient(app)

    try:
        print("[3/5] Uploading image via POST /api/upload...", flush=True)
        with open(test_img, "rb") as f:
            up_res = client.post("/api/upload", files={"file": ("test_crop_first_page.png", f, "image/png")})
        assert up_res.status_code == 200, f"Upload failed: {up_res.text}"
        up_data = up_res.json()
        job_id = up_data["job_id"]
        boxes = up_data["boxes"]
        print(f"  -> Job ID: {job_id}, detected boxes: {len(boxes)}", flush=True)

        print("[4/5] Triggering POST /api/process (quality_preset='1440p')...", flush=True)
        proc_payload = {
            "job_id": job_id,
            "boxes": boxes,
            "quality_preset": "1440p",
            "noise_level": 1
        }
        proc_res = client.post("/api/process", json=proc_payload)
        assert proc_res.status_code == 200, f"Process trigger failed: {proc_res.text}"
        print("  -> Process queued:", proc_res.json(), flush=True)

        print("[5/5] Polling GET /api/status/{job_id} until completion...", flush=True)
        max_retries = 25
        status_data = None
        for i in range(max_retries):
            time.sleep(0.5)
            st_res = client.get(f"/api/status/{job_id}")
            assert st_res.status_code == 200, f"Status check failed: {st_res.text}"
            status_data = st_res.json()
            print(f"  Poll {i+1}: status={status_data['status']}, progress={status_data['progress']}%, msg={status_data.get('message')}", flush=True)
            if status_data["status"] in ["completed", "failed"]:
                break

        assert status_data["status"] == "completed", f"Job failed: {status_data}"
        assert len(status_data["output_files"]) == len(boxes), f"Expected {len(boxes)} exported panels"
        
        for panel in status_data["output_files"]:
            print(f"  Exported: {panel['filename']}, size={panel['width']}x{panel['height']}, url={panel['url']}", flush=True)
            assert os.path.exists(panel["file_path"]), f"Exported file {panel['file_path']} does not exist on disk"
            # Verify resolution meets 1440p requirement (>= 1440 short side OR >= 2560 long side)
            short_side = min(panel['width'], panel['height'])
            long_side = max(panel['width'], panel['height'])
            assert short_side >= 1440 or long_side >= 2560, f"Panel {panel['filename']} did not meet 1440p preset ({short_side}x{long_side})"

        print("\nSUCCESS: Crop-first adaptive upscaling pipeline verified completely!", flush=True)

    finally:
        if os.path.exists(test_img):
            os.remove(test_img)

if __name__ == "__main__":
    test_crop_first()
