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

    min_area = (orig_w * orig_h) * 0.02   # Ignore tiny specks (< 2% page)
    max_area = (orig_w * orig_h) * 0.95   # Ignore outer frame border (> 95% page)

    candidate_boxes = []

    # 2. Primary: White-gutter foreground detection (works great for full-color & white-gutter comics)
    # Pixels darker than 240 are panel content/borders; pure white (>= 240) is gutter
    _, non_white = cv2.threshold(blurred, 240, 255, cv2.THRESH_BINARY_INV)
    fg_contours, _ = cv2.findContours(non_white, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    for cnt in fg_contours:
        x, y, w, h = cv2.boundingRect(cnt)
        area = w * h
        if min_area <= area <= max_area:
            aspect = w / float(h)
            if 0.15 <= aspect <= 7.0:
                candidate_boxes.append((x, y, w, h))

    # If speech bubbles bridged panels into <= 1 giant box, erode slightly to break bridges
    if len(candidate_boxes) <= 1:
        erode_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        eroded = cv2.erode(non_white, erode_kernel, iterations=1)
        eroded_contours, _ = cv2.findContours(eroded, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        eroded_boxes = []
        for cnt in eroded_contours:
            x, y, w, h = cv2.boundingRect(cnt)
            area = w * h
            if min_area <= area <= max_area:
                aspect = w / float(h)
                if 0.15 <= aspect <= 7.0:
                    eroded_boxes.append((x, y, w, h))
        if len(eroded_boxes) > len(candidate_boxes):
            candidate_boxes = eroded_boxes

    # 3. Fallback: Adaptive threshold + line-based gutter detection (for dark-gutter or faint-border pages)
    if len(candidate_boxes) < 2:
        thresh = cv2.adaptiveThreshold(
            blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 15, 3
        )

        kernel_len_h = max(20, orig_w // 50)
        kernel_len_v = max(20, orig_h // 50)

        kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_len_h, 1))
        kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, kernel_len_v))

        horizontal_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel_h)
        vertical_lines = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel_v)

        # Bridge gaps in panel borders caused by overlapping speech bubbles
        bridge_h = cv2.getStructuringElement(cv2.MORPH_RECT, (max(30, orig_w // 8), 1))
        bridge_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(30, orig_h // 8)))
        horizontal_lines = cv2.morphologyEx(horizontal_lines, cv2.MORPH_CLOSE, bridge_h)
        vertical_lines = cv2.morphologyEx(vertical_lines, cv2.MORPH_CLOSE, bridge_v)

        border_mask = cv2.add(horizontal_lines, vertical_lines)
        dilate_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        dilated_borders = cv2.dilate(border_mask, dilate_kernel, iterations=2)

        cavities = cv2.bitwise_not(dilated_borders)
        close_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        cavities = cv2.morphologyEx(cavities, cv2.MORPH_CLOSE, close_kernel)

        contours, _ = cv2.findContours(cavities, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)

        fallback_boxes = []
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            area = w * h
            if min_area <= area <= max_area:
                aspect = w / float(h)
                if 0.15 <= aspect <= 7.0:
                    fallback_boxes.append((x, y, w, h))

        if len(fallback_boxes) >= 2:
            candidate_boxes = fallback_boxes
        elif len(fallback_boxes) > len(candidate_boxes):
            candidate_boxes = fallback_boxes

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

    # Remove outer container boxes that enclose 2 or more smaller boxes
    filtered_containers = []
    for i, (ax, ay, aw, ah) in enumerate(candidate_boxes):
        contained_count = 0
        for j, (bx, by, bw, bh) in enumerate(candidate_boxes):
            if i == j or (bw * bh) >= (aw * ah) * 0.9:
                continue
            ix1 = max(ax, bx)
            iy1 = max(ay, by)
            ix2 = min(ax + aw, bx + bw)
            iy2 = min(ay + ah, by + bh)
            inter_area = max(0, ix2 - ix1) * max(0, iy2 - iy1)
            if (bw * bh) > 0 and (inter_area / (bw * bh)) > 0.80:
                contained_count += 1
        if contained_count < 2:
            filtered_containers.append((ax, ay, aw, ah))
    if filtered_containers:
        candidate_boxes = filtered_containers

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

    # Post-detection merge pass to fix false splits (e.g. bright object inside a panel)
    boxes_filtered = _merge_false_splits(boxes_filtered, gray, orig_w, orig_h)

    # Sort boxes in reading order: top-to-bottom
    bucket_size = max(10, int(orig_h * 0.12))
    boxes_filtered.sort(key=lambda b: (b[1] // bucket_size, b[0]))

    # Convert to normalized coordinates (0.0 to 1.0), expanding slightly outward
    # to compensate for border dilation so no panel area is wasted
    pad_out = max(2, int(min(orig_w, orig_h) * 0.004))
    normalized_boxes = []
    for x, y, w, h in boxes_filtered:
        ex1 = max(0, x - pad_out)
        ey1 = max(0, y - pad_out)
        ex2 = min(orig_w, x + w + pad_out)
        ey2 = min(orig_h, y + h + pad_out)
        normalized_boxes.append({
            "id": str(uuid.uuid4()),
            "x": round(float(ex1) / orig_w, 4),
            "y": round(float(ey1) / orig_h, 4),
            "width": round(float(ex2 - ex1) / orig_w, 4),
            "height": round(float(ey2 - ey1) / orig_h, 4),
        })

    return normalized_boxes


def _merge_false_splits(
    boxes: List[tuple],
    gray: np.ndarray,
    orig_w: int,
    orig_h: int
) -> List[tuple]:
    """
    Merge boxes that were falsely split by bright internal artwork (e.g., a white window frame).
    Two vertically adjacent boxes are merged if:
      - Their left and right X-edges align within 2% of page width, AND
      - The vertical gap between them is smaller than the estimated true gutter thickness
        (min ~1% of page height) OR the gap strip contains dark/colored pixels (not pure gutter).
    """
    if len(boxes) <= 1:
        return boxes

    x_tol = max(6, int(orig_w * 0.04))
    min_gutter = max(8, int(orig_h * 0.01))

    # Estimate true gutter thickness from positive vertical gaps between aligned boxes
    gaps = []
    for i in range(len(boxes)):
        ax, ay, aw, ah = boxes[i]
        for j in range(i + 1, len(boxes)):
            bx, by, bw, bh = boxes[j]
            if abs(ax - bx) <= x_tol and abs((ax + aw) - (bx + bw)) <= x_tol:
                top_b, bot_b = (boxes[i], boxes[j]) if ay < by else (boxes[j], boxes[i])
                gap = bot_b[1] - (top_b[1] + top_b[3])
                if gap > 0:
                    gaps.append(gap)

    true_gutter = max(min_gutter, int(np.median(gaps))) if gaps else min_gutter

    merged = list(boxes)
    changed = True
    while changed:
        changed = False
        merged.sort(key=lambda b: b[1])
        next_boxes = []
        skip = set()

        for i in range(len(merged)):
            if i in skip:
                continue
            ax, ay, aw, ah = merged[i]
            did_merge = False

            for j in range(i + 1, len(merged)):
                if j in skip:
                    continue
                bx, by, bw, bh = merged[j]

                # Check left & right X-edge alignment within 2% tolerance
                if abs(ax - bx) <= x_tol and abs((ax + aw) - (bx + bw)) <= x_tol:
                    gap = by - (ay + ah)
                    # Skip only if they overlap heavily (> 2% of page height)
                    if gap < -int(orig_h * 0.02):
                        continue

                    should_merge = gap < true_gutter
                    if not should_merge and gap > 0:
                        # Check if the gap strip contains dark/colored pixels instead of pure white gutter
                        gx1 = max(0, min(ax, bx))
                        gx2 = min(orig_w, max(ax + aw, bx + bw))
                        gy1 = max(0, ay + ah)
                        gy2 = min(orig_h, by)
                        if gy2 > gy1 and gx2 > gx1:
                            strip = gray[gy1:gy2, gx1:gx2]
                            if float(np.mean(strip)) < 235.0:
                                should_merge = True

                    if should_merge:
                        nx1 = min(ax, bx)
                        ny1 = min(ay, by)
                        nx2 = max(ax + aw, bx + bw)
                        ny2 = max(ay + ah, by + bh)
                        ax, ay, aw, ah = nx1, ny1, nx2 - nx1, ny2 - ny1
                        skip.add(j)
                        did_merge = True
                        changed = True

            next_boxes.append((ax, ay, aw, ah))
        merged = next_boxes

    return merged
