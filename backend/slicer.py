import os
from typing import Dict, Any, Tuple
from PIL import Image

def crop_panel_with_padding(
    image_path: str,
    box: Dict[str, Any],
    padding: int = 16
) -> Tuple[Image.Image, Tuple[int, int, int, int], Tuple[int, int]]:
    """
    Crops a panel from the original image using normalized coordinates (0.0 to 1.0),
    expanding the crop box by `padding` pixels on each side (clamped to image boundaries).

    Returns:
        (cropped_img, (pad_left, pad_top, pad_right, pad_bottom), (unpadded_w, unpadded_h))
    """
    with Image.open(image_path) as img:
        img_w, img_h = img.size

        nx = float(box.get("x", 0.0))
        ny = float(box.get("y", 0.0))
        nw = float(box.get("width", 0.0))
        nh = float(box.get("height", 0.0))

        # Clamp normalized coordinates
        nx = max(0.0, min(1.0, nx))
        ny = max(0.0, min(1.0, ny))
        nw = max(0.001, min(1.0 - nx, nw))
        nh = max(0.001, min(1.0 - ny, nh))

        # Pixel coordinates on original image
        px1 = int(round(nx * img_w))
        py1 = int(round(ny * img_h))
        px2 = int(round((nx + nw) * img_w))
        py2 = int(round((ny + nh) * img_h))

        px2 = max(px1 + 1, min(img_w, px2))
        py2 = max(py1 + 1, min(img_h, py2))

        unpadded_w = px2 - px1
        unpadded_h = py2 - py1

        # Apply padding clamped to image boundary
        padded_x1 = max(0, px1 - padding)
        padded_y1 = max(0, py1 - padding)
        padded_x2 = min(img_w, px2 + padding)
        padded_y2 = min(img_h, py2 + padding)

        pad_left = px1 - padded_x1
        pad_top = py1 - padded_y1
        pad_right = padded_x2 - px2
        pad_bottom = padded_y2 - py2

        cropped = img.crop((padded_x1, padded_y1, padded_x2, padded_y2))
        # Ensure image is in memory
        cropped_copy = cropped.copy()

    return cropped_copy, (pad_left, pad_top, pad_right, pad_bottom), (unpadded_w, unpadded_h)


def trim_padding_and_save(
    upscaled_image_path: str,
    output_path: str,
    padding: Tuple[int, int, int, int],
    scale: int
) -> Tuple[int, int]:
    """
    Trims off `padding * scale` from (left, top, right, bottom) of the upscaled image
    and saves the final cropped panel.

    Returns:
        (final_width, final_height)
    """
    pad_left, pad_top, pad_right, pad_bottom = padding

    with Image.open(upscaled_image_path) as img:
        w, h = img.size

        crop_x1 = pad_left * scale
        crop_y1 = pad_top * scale
        crop_x2 = w - (pad_right * scale)
        crop_y2 = h - (pad_bottom * scale)

        crop_x2 = max(crop_x1 + 1, crop_x2)
        crop_y2 = max(crop_y1 + 1, crop_y2)

        final_crop = img.crop((crop_x1, crop_y1, crop_x2, crop_y2))
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        final_crop.save(output_path, "PNG", compress_level=3)
        final_w, final_h = final_crop.size

    return final_w, final_h
