"""
ForestWatch AI - Image Processing Module
Provides image loading, validation, format conversion, normalization,
resizing, nodata masking, and visualization overlays.
Supports both OpenCV and pure NumPy/SciPy/Pillow fallbacks.
"""

import io
import os
import logging
from typing import Tuple, Optional, Dict, Any, Union
import numpy as np
from PIL import Image

# Check for OpenCV
try:
    import cv2
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

# Check for Rasterio
try:
    import rasterio
    from rasterio.enums import Resampling
    HAS_RASTERIO = True
except ImportError:
    HAS_RASTERIO = False

# Check for SciPy
try:
    from scipy import ndimage
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

logger = logging.getLogger("ForestWatch.ImageProcessing")


def validate_image_file(file_or_path: Union[str, bytes, io.BytesIO]) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Validates whether an input file or buffer is a valid readable image.
    Returns:
        (is_valid, error_message_or_info, metadata_dict)
    """
    metadata: Dict[str, Any] = {
        "width": 0,
        "height": 0,
        "channels": 0,
        "format": "UNKNOWN",
        "mode": "UNKNOWN",
        "is_geotiff": False
    }

    if file_or_path is None:
        return False, "No image file provided.", metadata

    # 1. Try Rasterio if it's a file path or bytes buffer (for GeoTIFFs)
    if HAS_RASTERIO and isinstance(file_or_path, str) and os.path.exists(file_or_path):
        try:
            with rasterio.open(file_or_path) as src:
                metadata["width"] = src.width
                metadata["height"] = src.height
                metadata["channels"] = src.count
                metadata["format"] = "GeoTIFF" if src.crs else "TIFF"
                metadata["is_geotiff"] = bool(src.crs)
                metadata["crs"] = str(src.crs) if src.crs else None
                metadata["bounds"] = src.bounds._asdict() if src.bounds else None
                metadata["transform"] = list(src.transform) if src.transform else None
                metadata["nodata"] = src.nodata
                return True, "Valid geospatial raster", metadata
        except Exception as e:
            logger.debug("Rasterio could not open file as geospatial raster: %s", str(e))

    # 2. Try Pillow for standard formats (PNG, JPEG, TIFF)
    try:
        if isinstance(file_or_path, (bytes, bytearray)):
            img = Image.open(io.BytesIO(file_or_path))
        elif hasattr(file_or_path, "read"):
            # Streamlit UploadedFile or BytesIO
            file_or_path.seek(0)
            img = Image.open(file_or_path)
            file_or_path.seek(0)
        else:
            img = Image.open(file_or_path)

        metadata["width"] = img.width
        metadata["height"] = img.height
        metadata["format"] = img.format or "IMAGE"
        metadata["mode"] = img.mode
        metadata["channels"] = len(img.getbands())
        return True, "Valid image file", metadata
    except Exception as e:
        logger.warning("Image validation failed: %s", str(e))
        return False, f"Invalid or unreadable image file: {str(e)}", metadata


def load_image_as_array(
    file_or_path: Union[str, bytes, io.BytesIO],
    target_channels: int = 3
) -> Tuple[Optional[np.ndarray], Dict[str, Any]]:
    """
    Loads an image into a standard NumPy float32 array in range [0, 1] or uint8 [0, 255].
    Returns (array, metadata).
    For multispectral images with >= 4 bands, retains all bands in shape (H, W, C).
    """
    valid, msg, meta = validate_image_file(file_or_path)
    if not valid:
        logger.error("Cannot load invalid image: %s", msg)
        return None, {"error": msg}

    # Handle GeoTIFF via Rasterio if available and is path
    if HAS_RASTERIO and isinstance(file_or_path, str) and os.path.exists(file_or_path) and meta.get("is_geotiff"):
        try:
            with rasterio.open(file_or_path) as src:
                data = src.read()  # (C, H, W)
                # Transpose to (H, W, C)
                data = np.transpose(data, (1, 2, 0)).astype(np.float32)
                meta["raw_shape"] = data.shape
                return data, meta
        except Exception as e:
            logger.warning("Failed to read with rasterio, falling back to PIL: %s", str(e))

    # Fallback to PIL
    try:
        if isinstance(file_or_path, (bytes, bytearray)):
            pil_img = Image.open(io.BytesIO(file_or_path))
        elif hasattr(file_or_path, "read"):
            file_or_path.seek(0)
            pil_img = Image.open(file_or_path)
        else:
            pil_img = Image.open(file_or_path)

        if target_channels == 3 and pil_img.mode != "RGB":
            pil_img = pil_img.convert("RGB")
        elif target_channels == 1 and pil_img.mode != "L":
            pil_img = pil_img.convert("L")

        arr = np.array(pil_img, dtype=np.float32)
        if arr.ndim == 2:
            arr = np.expand_dims(arr, axis=-1)
        meta["raw_shape"] = arr.shape
        return arr, meta
    except Exception as e:
        logger.error("Failed to load image as array: %s", str(e))
        return None, {"error": str(e)}


def align_or_resize_images(
    img_early: np.ndarray,
    img_late: np.ndarray,
    allow_resize: bool = True
) -> Tuple[np.ndarray, np.ndarray, bool, str]:
    """
    Checks dimensions between earlier and later images.
    If dimensions differ:
      - If allow_resize=True, resizes img_late to match img_early dimensions with bilinear interpolation.
      - If allow_resize=False, returns an error message.
    Returns: (aligned_early, aligned_late, resized_flag, message)
    """
    if img_early is None or img_late is None:
        return img_early, img_late, False, "One or both images are missing."

    h1, w1 = img_early.shape[:2]
    h2, w2 = img_late.shape[:2]

    if (h1, w1) == (h2, w2):
        return img_early, img_late, False, "Image dimensions match exactly."

    if not allow_resize:
        return img_early, img_late, False, (
            f"Image dimension mismatch: earlier image is {w1}x{h1}, "
            f"later image is {w2}x{h2}. Automatic resizing is disabled."
        )

    # Perform resizing
    logger.info("Resizing later image from (%d, %d) to match earlier image (%d, %d)", w2, h2, w1, h1)
    
    if HAS_OPENCV:
        resized_late = cv2.resize(img_late, (w1, h1), interpolation=cv2.INTER_LINEAR)
        if resized_late.ndim == 2 and img_early.ndim == 3:
            resized_late = np.expand_dims(resized_late, axis=-1)
    else:
        # Pillow resize
        if img_late.ndim == 2 or (img_late.ndim == 3 and img_late.shape[2] == 1):
            pil_im = Image.fromarray(np.squeeze(img_late).astype(np.uint8))
            resized_pil = pil_im.resize((w1, h1), Image.Resampling.BILINEAR)
            resized_late = np.expand_dims(np.array(resized_pil, dtype=np.float32), axis=-1)
        else:
            # Multi-channel resize per channel or RGB
            if img_late.shape[2] == 3:
                norm_late = np.clip(img_late, 0, 255).astype(np.uint8)
                pil_im = Image.fromarray(norm_late)
                resized_pil = pil_im.resize((w1, h1), Image.Resampling.BILINEAR)
                resized_late = np.array(resized_pil, dtype=np.float32)
            else:
                # Channel by channel
                channels = []
                for c in range(img_late.shape[2]):
                    ch_pil = Image.fromarray(img_late[:, :, c])
                    ch_res = ch_pil.resize((w1, h1), Image.Resampling.BILINEAR)
                    channels.append(np.array(ch_res, dtype=np.float32))
                resized_late = np.stack(channels, axis=-1)

    msg = f"Later image automatically resized from {w2}x{h2} to {w1}x{h1} to match earlier image extent."
    return img_early, resized_late, True, msg


def normalize_to_uint8(arr: np.ndarray) -> np.ndarray:
    """Normalizes an image array to 0-255 uint8 safely."""
    if arr is None or arr.size == 0:
        return np.zeros((1, 1, 3), dtype=np.uint8)

    arr_clean = np.nan_to_num(arr, nan=0.0, posinf=255.0, neginf=0.0)
    min_val = np.min(arr_clean)
    max_val = np.max(arr_clean)

    if max_val <= 1.0 and min_val >= 0.0:
        # Already normalized float [0, 1]
        return np.clip(arr_clean * 255.0, 0, 255).astype(np.uint8)
    elif max_val <= 255.0 and min_val >= 0.0 and max_val > 1.0:
        return np.clip(arr_clean, 0, 255).astype(np.uint8)
    elif max_val > min_val:
        # Scale arbitrary range (e.g. 16-bit Sentinel-2 SR 0-10000) using 2nd-98th percentile stretch
        valid_pixels = arr_clean[arr_clean > 0]
        if valid_pixels.size > 100:
            p2 = float(np.percentile(valid_pixels, 2))
            p98 = float(np.percentile(valid_pixels, 98))
            if p98 > p2:
                scaled = (arr_clean - p2) / (p98 - p2) * 255.0
                return np.clip(scaled, 0, 255).astype(np.uint8)
        scaled = (arr_clean - min_val) / (max_val - min_val) * 255.0
        return np.clip(scaled, 0, 255).astype(np.uint8)
    else:
        return np.zeros(arr.shape, dtype=np.uint8)


def create_change_overlay(
    base_image: np.ndarray,
    change_mask: np.ndarray,
    color_rgb: Tuple[int, int, int] = (255, 30, 30),
    alpha: float = 0.55
) -> np.ndarray:
    """
    Overlays a binary change mask (True/1 for change) onto base_image in bright color.
    Returns RGB uint8 array (H, W, 3).
    """
    base_uint8 = normalize_to_uint8(base_image)
    if base_uint8.ndim == 2:
        base_uint8 = np.stack([base_uint8] * 3, axis=-1)
    elif base_uint8.ndim == 3 and base_uint8.shape[2] == 1:
        base_uint8 = np.concatenate([base_uint8] * 3, axis=-1)
    elif base_uint8.ndim == 3 and base_uint8.shape[2] > 3:
        base_uint8 = base_uint8[:, :, :3]

    overlay = base_uint8.copy()
    mask_bool = (change_mask > 0)

    # Highlight changed pixels
    for c in range(3):
        overlay[mask_bool, c] = np.clip(
            (1.0 - alpha) * base_uint8[mask_bool, c] + alpha * color_rgb[c],
            0,
            255
        ).astype(np.uint8)

    return overlay


def array_to_png_bytes(arr: np.ndarray) -> bytes:
    """Converts a numpy array (uint8 or float) to PNG byte stream for download or UI."""
    uint8_arr = normalize_to_uint8(arr)
    if uint8_arr.ndim == 3 and uint8_arr.shape[2] == 1:
        uint8_arr = uint8_arr.squeeze(-1)
    
    pil_img = Image.fromarray(uint8_arr)
    buffer = io.BytesIO()
    pil_img.save(buffer, format="PNG")
    return buffer.getvalue()
