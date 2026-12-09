import os
import sys
import stat
import zipfile
import logging
import threading
import urllib.request
import subprocess
from typing import Optional, Callable
from PIL import Image

logger = logging.getLogger(__name__)

BIN_DIR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin"))
BINARY_NAME = "realesrgan-ncnn-vulkan.exe" if sys.platform.startswith("win") else "realesrgan-ncnn-vulkan"
REALESRGAN_EXE = os.path.join(BIN_DIR, BINARY_NAME)
MODELS_DIR = os.path.join(BIN_DIR, "models")

DOWNLOAD_URLS = {
    "win": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip",
    "linux": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip",
    "darwin": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-macos.zip",
}

_download_lock = threading.Lock()

PRESET_TARGETS = {
    "1080p": (1080, 1920),
    "1440p": (1440, 2560),
    "4k": (2160, 3840),
}

def is_realesrgan_available() -> bool:
    """Check if realesrgan-ncnn-vulkan binary and models/ folder exist in backend/bin."""
    return os.path.isfile(REALESRGAN_EXE) and os.path.isdir(MODELS_DIR)

def _get_download_url() -> str:
    if sys.platform.startswith("win"):
        return DOWNLOAD_URLS["win"]
    if sys.platform.startswith("darwin"):
        return DOWNLOAD_URLS["darwin"]
    return DOWNLOAD_URLS["linux"]

def ensure_realesrgan_ready(
    progress_callback: Optional[Callable[[str, int, str], None]] = None
) -> None:
    """
    Ensures the Real-ESRGAN binary and models exist in backend/bin/.
    If missing, downloads and extracts the official portable bundle thread-safely.
    progress_callback(status, progress_pct, message)
    """
    if is_realesrgan_available():
        return

    with _download_lock:
        if is_realesrgan_available():
            return

        os.makedirs(BIN_DIR, exist_ok=True)
        url = _get_download_url()
        zip_path = os.path.join(BIN_DIR, "realesrgan_temp.zip")

        try:
            if progress_callback:
                progress_callback("downloading", 0, "First-time setup: Downloading AI model (0%)...")

            req = urllib.request.Request(url, headers={"User-Agent": "Panelify/1.0"})
            with urllib.request.urlopen(req, timeout=60) as resp:
                total_size = int(resp.headers.get("Content-Length") or 0)
                downloaded = 0
                chunk_size = 65536
                last_pct = -1

                with open(zip_path, "wb") as out_file:
                    while True:
                        chunk = resp.read(chunk_size)
                        if not chunk:
                            break
                        out_file.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0 and progress_callback:
                            pct = min(95, int((downloaded / total_size) * 100))
                            if pct != last_pct:
                                last_pct = pct
                                progress_callback(
                                    "downloading",
                                    pct,
                                    f"First-time setup: Downloading AI model ({pct}%)..."
                                )

            if progress_callback:
                progress_callback("downloading", 98, "First-time setup: Extracting AI model...")

            with zipfile.ZipFile(zip_path, "r") as zf:
                zf.extractall(BIN_DIR)

            if not sys.platform.startswith("win") and os.path.isfile(REALESRGAN_EXE):
                st = os.stat(REALESRGAN_EXE)
                os.chmod(REALESRGAN_EXE, st.st_mode | stat.S_IEXEC | stat.S_IXGRP | stat.S_IXOTH)

            if not is_realesrgan_available():
                raise RuntimeError("Extraction completed, but realesrgan binary or models/ folder is still missing.")

        except Exception as e:
            logger.error(f"Failed to download Real-ESRGAN: {e}")
            raise RuntimeError(f"First-time AI model download failed: {e}") from e
        finally:
            if os.path.exists(zip_path):
                try:
                    os.remove(zip_path)
                except Exception:
                    pass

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

def run_realesrgan_cli(
    input_path: str,
    output_path: str,
    tile_size: int = 256,
) -> None:
    """
    Invoke realesrgan-ncnn-vulkan with Vulkan API and tiled processing:
    -n realesrgan-x4plus-anime
    -s 4 (native 4x; never pass -s 2)
    -t tile_size (256 for Intel Iris Xe / 16GB RAM)
    -f png (lossless)
    -m models (relative to cwd=BIN_DIR)
    Raises RuntimeError if binary is missing or exits non-zero.
    """
    if not is_realesrgan_available():
        raise RuntimeError(f"{BINARY_NAME} not found at {REALESRGAN_EXE}")

    abs_input = os.path.abspath(input_path)
    abs_output = os.path.abspath(output_path)

    cmd = [
        REALESRGAN_EXE,
        "-i", abs_input,
        "-o", abs_output,
        "-n", "realesrgan-x4plus-anime",
        "-s", "4",
        "-t", str(tile_size),
        "-f", "png",
        "-m", "models",
    ]

    logger.info(f"Executing Real-ESRGAN CLI: {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=BIN_DIR, capture_output=True, text=True)
    if result.returncode != 0 or not os.path.exists(abs_output):
        err_msg = (result.stderr or result.stdout or "Unknown error").strip()
        logger.error(f"Real-ESRGAN failed (code {result.returncode}): {err_msg}")
        raise RuntimeError(f"Real-ESRGAN failed (code {result.returncode}): {err_msg}")

def upscale_panel(
    input_path: str,
    output_path: str,
    scale_factor: int,
    tile_size: int = 256,
    progress_callback: Optional[Callable[[str, int, str], None]] = None
) -> str:
    """
    Upscale a cropped (and padded) panel by scale_factor (1, 2, 4, 8) using Real-ESRGAN:
    - scale_factor == 1: directly saves image to output_path.
    - scale_factor == 2: runs one native 4x pass, then downscales cleanly to 2x with Pillow LANCZOS.
    - scale_factor == 4: runs one native 4x pass.
    - scale_factor == 8: runs two native 4x passes (16x), then downscales cleanly to 8x with Pillow LANCZOS.
    """
    if scale_factor <= 1:
        with Image.open(input_path) as img:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            img.save(output_path, "PNG", compress_level=3)
        return output_path

    ensure_realesrgan_ready(progress_callback=progress_callback)

    with Image.open(input_path) as img:
        orig_w, orig_h = img.size

    target_w = orig_w * scale_factor
    target_h = orig_h * scale_factor

    passes_needed = 2 if scale_factor >= 8 else 1
    current_input = input_path
    temp_files = []

    try:
        for pass_num in range(1, passes_needed + 1):
            pass_output = f"{output_path}_pass{pass_num}.png"
            temp_files.append(pass_output)

            run_realesrgan_cli(
                input_path=current_input,
                output_path=pass_output,
                tile_size=tile_size,
            )
            current_input = pass_output

        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with Image.open(current_input) as img:
            cur_w, cur_h = img.size
            if cur_w != target_w or cur_h != target_h:
                resized = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
                resized.save(output_path, "PNG", compress_level=3)
            else:
                img.save(output_path, "PNG", compress_level=3)

    finally:
        for tf in temp_files:
            if os.path.exists(tf) and tf != output_path:
                try:
                    os.remove(tf)
                except Exception:
                    pass

    return output_path
