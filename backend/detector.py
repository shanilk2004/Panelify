import cv2
import numpy as np
import uuid
from typing import List, Dict, Any

def detect_panels(image_path: str) -> List[Dict[str, Any]]:
    """
    Detect comic/manga panel bounding boxes using OpenCV contour and gutter analysis.
    Returns normalized coordinates (0.0 to 1.0): { id, x, y, width, height }
    """
    img = cv2.imread(image_path)
    if img is None:
        raise ValueError(f"Could not load image at {image_path}")

    orig_h, orig_w = img.shape[:2]
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # 1. Blur slightly to eliminate screentones / fine hatch noise
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)

    # 2. Adaptive thresholding: gutters & paper become 0, borders & inks become 255
    thresh = cv2.adaptiveThreshold(
        blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 15, 3
    )

    # 3. Detect long horizontal and vertical lines (panel borders)
    kernel_len_h = max(20, orig_w // 50)
    kernel_len_v = max(20, orig_h // 50)

    kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_len_h, 1))
    kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, kernel_len_v))

    horizontal_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel_h)
    vertical_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel_v)

    # Combined border frame mask
    border_mask = cv2.add(horizontal_lines, vertical_lines)

    # Dilate border lines to bridge small gaps (dialogue balloon overlap or broken borders)
    dilate_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    dilated_borders = cv2.dilate(border_mask, dilate_kernel, iterations=2)

    # 4. Invert so panel cavities are white and borders are black
    cavities = cv2.bitwise_not(dilated_borders)

    # 5. Extract contours of panel cavities
    contours, _ = cv2.findContours(cavities, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    min_area = (orig_w * orig_h) * 0.02   # Ignore tiny specks (< 2% page)
    max_area = (orig_w * orig_h) * 0.95   # Ignore outer frame border (> 95% page)

    candidate_boxes = []

    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        area = w * h
        if min_area <= area <= max_area:
            aspect = w / float(h)
            if 0.15 <= aspect <= 7.0:
                candidate_boxes.append((x, y, w, h))

    # Fallback to direct contour analysis if gutter lines didn't yield clean enclosed boxes
    if len(candidate_boxes) == 0:
        inv_thresh = cv2.bitwise_not(thresh)
        direct_contours, _ = cv2.findContours(inv_thresh, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
        for cnt in direct_contours:
            x, y, w, h = cv2.boundingRect(cnt)
            area = w * h
            if min_area <= area <= max_area:
                candidate_boxes.append((x, y, w, h))

    # Fallback: single centered box if page has no borders
    if len(candidate_boxes) == 0:
        candidate_boxes = [(
            int(orig_w * 0.05),
            int(orig_h * 0.05),
            int(orig_w * 0.90),
            int(orig_h * 0.90)
        )]

    # Deduplicate overlapping boxes
    candidate_boxes.sort(key=lambda b: b[2] * b[3], reverse=True)
    boxes_filtered = []

    for bx, by, bw, bh in candidate_boxes:
        overlap = False
        box_area = bw * bh
        for kx, ky, kw, kh in boxes_filtered:
            ix1 = max(bx, kx)
            iy1 = max(by, ky)
            ix2 = min(bx + bw, kx + kw)
            iy2 = min(by + bh, ky + kh)

            inter_w = max(0, ix2 - ix1)
            inter_h = max(0, iy2 - iy1)
            inter_area = inter_w * inter_h

            if box_area > 0 and (inter_area / box_area) > 0.65:
                overlap = True
                break
        if not overlap:
            boxes_filtered.append((bx, by, bw, bh))

    # Sort boxes in reading order: top-to-bottom
    bucket_size = max(10, int(orig_h * 0.12))
    boxes_filtered.sort(key=lambda b: (b[1] // bucket_size, b[0]))

    # Convert to normalized coordinates (0.0 to 1.0)
    normalized_boxes = []
    for x, y, w, h in boxes_filtered:
        normalized_boxes.append({
            "id": str(uuid.uuid4()),
            "x": round(float(x) / orig_w, 4),
            "y": round(float(y) / orig_h, 4),
            "width": round(float(w) / orig_w, 4),
            "height": round(float(h) / orig_h, 4),
        })

    return normalized_boxes
