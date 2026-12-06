import os
import subprocess
import logging
from typing import Tuple
from PIL import Image

logger = logging.getLogger(__name__)

BIN_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin")
WAIFU2X_EXE = os.path.join(BIN_DIR, "waifu2x-ncnn-vulkan.exe")

PRESET_TARGETS = {
    "1080p": (1080, 1920),
    "1440p": (1440, 2560),
    "4k": (2160, 3840),
}

def is_waifu2x_available() -> bool:
    """Check if waifu2x-ncnn-vulkan.exe exists in backend/bin."""
    return os.path.isfile(WAIFU2X_EXE)

def calculate_adaptive_scale(width: int, height: int, preset: str = "1440p") -> int:
    """
    Check the raw cropped panel dimensions (w, h). Determine the minimum power-of-2
    scale factor (1, 2, 4, or 8 max) needed so that:
        min(w, h) * scale >= target_short OR max(w, h) * scale >= target_long

    If scale == 1 (panel already meets the target), returns 1.
    """
    target_short, target_long = PRESET_TARGETS.get(preset.lower(), (1440, 2560))
    short_side = min(width, height)
    long_side = max(width, height)

    for scale in [1, 2, 4, 8]:
        if (short_side * scale >= target_short) or (long_side * scale >= target_long):
            return scale

    return 8

def run_waifu2x_cli(
    input_path: str,
    output_path: str,
    scale: int = 2,
    noise_level: int = 1,
    tile_size: int = 256,
    threads: str = "1:2:2"
) -> bool:
    """
    Invoke waifu2x-ncnn-vulkan with Vulkan API and tiled processing:
    -s scale (2)
    -n noise_level (0, 1, 2, 3)
    -t tile_size (256 default)
    -j threads (1:2:2 or 1:1:1)
    -g 0 (Vulkan GPU device 0)
    -f png (lossless)
    """
    if not is_waifu2x_available():
        return False

    models_dir = os.path.join(BIN_DIR, "models-cunet")
    if not os.path.isdir(models_dir):
        models_dir = os.path.join(BIN_DIR, "models-upconv_7_anime_style_art_rgb")

    cmd = [
        WAIFU2X_EXE,
        "-i", input_path,
        "-o", output_path,
        "-s", str(scale),
        "-n", str(noise_level),
        "-t", str(tile_size),
        "-j", threads,
        "-g", "0",
        "-f", "png"
    ]
    if os.path.isdir(models_dir):
        cmd.extend(["-m", models_dir])

    logger.info(f"Executing waifu2x CLI: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error(f"waifu2x error (code {result.returncode}): {result.stderr}")
        return False
    return True

def upscale_panel(
    input_path: str,
    output_path: str,
    scale_factor: int,
    noise_level: int = 1,
    tile_size: int = 256
) -> str:
    """
    Upscale a cropped (and padded) panel by scale_factor (1, 2, 4, 8).
    - If scale_factor == 1: directly copies/saves image to output_path.
    - If waifu2x binary is present: runs chained 2x passes.
    - If waifu2x binary is missing: falls back to Pillow LANCZOS.
    """
    if scale_factor <= 1:
        with Image.open(input_path) as img:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            img.save(output_path, "PNG", compress_level=3)
        return output_path

    with Image.open(input_path) as img:
        orig_w, orig_h = img.size

    target_w = orig_w * scale_factor
    target_h = orig_h * scale_factor

    has_binary = is_waifu2x_available()

    if not has_binary:
        logger.info(f"waifu2x not found; upscaling panel {orig_w}x{orig_h} -> {target_w}x{target_h} via Lanczos")
        with Image.open(input_path) as img:
            rgb_img = img.convert("RGB")
            upscaled = rgb_img.resize((target_w, target_h), Image.Resampling.LANCZOS)
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            upscaled.save(output_path, "PNG", compress_level=3)
        return output_path

    current_input = input_path
    current_scale = 1
    temp_files = []
    pass_num = 1

    try:
        while current_scale < scale_factor:
            pass_output = f"{output_path}_pass{pass_num}.png"
            temp_files.append(pass_output)

            curr_noise = noise_level if pass_num == 1 else 0
            curr_tile = tile_size
            curr_threads = "1:2:2" if pass_num == 1 else "1:1:1"

            success = run_waifu2x_cli(
                input_path=current_input,
                output_path=pass_output,
                scale=2,
                noise_level=curr_noise,
                tile_size=curr_tile,
                threads=curr_threads
            )
            if not success or not os.path.exists(pass_output):
                raise RuntimeError(f"waifu2x failed during pass {pass_num}")

            current_input = pass_output
            current_scale *= 2
            pass_num += 1

        # Move or save final result to output_path
        with Image.open(current_input) as img:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            img.save(output_path, "PNG", compress_level=3)

    finally:
        for tf in temp_files:
            if os.path.exists(tf) and tf != output_path:
                try:
                    os.remove(tf)
                except Exception:
                    pass

    return output_path
