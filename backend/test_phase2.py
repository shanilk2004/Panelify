import os
import sys
import cv2
import numpy as np

print("[1/6] Starting test_phase2.py...", flush=True)

from detector import detect_panels
print("[2/6] Successfully imported detect_panels.", flush=True)

from fastapi.testclient import TestClient
from main import app
print("[3/6] Successfully imported TestClient and FastAPI app.", flush=True)

def create_synthetic_manga_page(output_path: str):
    """Draws a synthetic manga page with 3 clear bordered panels."""
    img = np.full((1200, 800, 3), 255, dtype=np.uint8) # White paper

    # Panel 1: Top wide panel
    cv2.rectangle(img, (50, 50), (750, 400), (0, 0, 0), thickness=6)
    cv2.circle(img, (200, 200), 50, (30, 30, 30), -1)

    # Panel 2: Bottom left
    cv2.rectangle(img, (50, 450), (380, 1150), (0, 0, 0), thickness=6)

    # Panel 3: Bottom right
    cv2.rectangle(img, (420, 450), (750, 1150), (0, 0, 0), thickness=6)

    cv2.imwrite(output_path, img)

def test_phase2():
    test_img = "test_page.png"
    print("[4/6] Generating synthetic manga page...", flush=True)
    create_synthetic_manga_page(test_img)

    try:
        print("[5/6] Testing detector.py directly on test page...", flush=True)
        boxes = detect_panels(test_img)
        print(f"  -> Detector found {len(boxes)} panels:")
        for idx, b in enumerate(boxes, start=1):
            print(f"     Panel {idx}: x={b['x']}, y={b['y']}, w={b['width']}, h={b['height']}", flush=True)
        assert len(boxes) >= 1, "Detector should find at least 1 box"

        print("[6/6] Testing POST /api/upload via TestClient...", flush=True)
        client = TestClient(app)
        with open(test_img, "rb") as f:
            response = client.post("/api/upload", files={"file": ("test_page.png", f, "image/png")})
        
        print(f"  -> Upload status code: {response.status_code}", flush=True)
        assert response.status_code == 200, f"Upload API failed: {response.text}"
        data = response.json()
        print("  -> Upload response data:", data, flush=True)
        assert "job_id" in data
        assert "preview_url" in data
        assert data["original_width"] == 800
        assert data["original_height"] == 1200
        assert len(data["boxes"]) >= 1
        print("\nSUCCESS: Phase 2 detector and upload flow verified completely!", flush=True)

    finally:
        if os.path.exists(test_img):
            os.remove(test_img)

if __name__ == "__main__":
    test_phase2()
