"""
ForestWatch AI - Forest-Change Detection Module
Implements actual image-comparison pipelines:
1. Approach A: RGB Image Difference with thresholding and morphological filtering.
2. Approach B: Multispectral Vegetation Index (NDVI) with zero-division safety.
"""

import time
import logging
from typing import Dict, Any, Optional, Tuple
import numpy as np

# Check for OpenCV
try:
    import cv2
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

# Check for SciPy
try:
    from scipy import ndimage
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

from modules.image_processing import (
    align_or_resize_images,
    normalize_to_uint8,
    create_change_overlay
)

logger = logging.getLogger("ForestWatch.ChangeDetection")


def apply_noise_filter(mask: np.ndarray, min_cluster_size: int = 3) -> np.ndarray:
    """
    Removes isolated single-pixel noise from a binary mask.
    Uses OpenCV morphological opening or SciPy binary opening.
    """
    if min_cluster_size <= 1:
        return mask

    uint8_mask = (mask > 0).astype(np.uint8)
    kernel_size = 3

    if HAS_OPENCV:
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_size, kernel_size))
        cleaned = cv2.morphologyEx(uint8_mask, cv2.MORPH_OPEN, kernel)
        return cleaned.astype(bool)
    elif HAS_SCIPY:
        structure = np.ones((kernel_size, kernel_size), dtype=bool)
        cleaned = ndimage.binary_opening(uint8_mask > 0, structure=structure)
        return cleaned
    else:
        # Fallback: simple 3x3 neighbor majority filter
        padded = np.pad(uint8_mask, 1, mode='constant', constant_values=0)
        neighbors = (
            padded[0:-2, 0:-2] + padded[0:-2, 1:-1] + padded[0:-2, 2:] +
            padded[1:-1, 0:-2] + padded[1:-1, 1:-1] + padded[1:-1, 2:] +
            padded[2:, 0:-2]   + padded[2:, 1:-1]   + padded[2:, 2:]
        )
        return (neighbors >= min_cluster_size) & (uint8_mask > 0)


def detect_rgb_difference(
    img_early: np.ndarray,
    img_late: np.ndarray,
    threshold: float = 30.0,
    filter_noise: bool = True,
    allow_resize: bool = True
) -> Dict[str, Any]:
    """
    APPROACH A: RGB Image Difference
    Calculates per-pixel differences between earlier and later RGB images.
    
    Args:
        img_early: Earlier image array (H, W, C)
        img_late: Later image array (H, W, C)
        threshold: Absolute difference threshold (typically 15.0 - 60.0)
        filter_noise: Whether to filter single-pixel noise
        allow_resize: Whether to automatically align dimensions
        
    Returns:
        Structured dictionary containing difference images, masks, and statistics.
    """
    start_time = time.time()
    
    # Validate and align
    early, late, was_resized, align_msg = align_or_resize_images(img_early, img_late, allow_resize=allow_resize)
    if early is None or late is None:
        return {"success": False, "error": align_msg}

    # Ensure 3-channel RGB for comparison
    e_rgb = early[:, :, :3] if early.shape[2] >= 3 else np.repeat(early[:, :, :1], 3, axis=-1)
    l_rgb = late[:, :, :3] if late.shape[2] >= 3 else np.repeat(late[:, :, :1], 3, axis=-1)

    # Normalize both to [0, 255] float
    e_norm = normalize_to_uint8(e_rgb).astype(np.float32)
    l_norm = normalize_to_uint8(l_rgb).astype(np.float32)

    # Calculate absolute difference per channel
    if HAS_OPENCV:
        diff_channels = cv2.absdiff(e_norm, l_norm)
    else:
        diff_channels = np.abs(e_norm - l_norm)

    # Compute Euclidean color distance or grayscale magnitude
    # Using Euclidean distance across R, G, B: sqrt(dR^2 + dG^2 + dB^2)
    diff_magnitude = np.sqrt(np.sum(diff_channels ** 2, axis=-1))

    # Binary change mask based on user threshold
    raw_mask = (diff_magnitude >= float(threshold))

    # Optional noise cleanup
    if filter_noise:
        change_mask = apply_noise_filter(raw_mask)
    else:
        change_mask = raw_mask

    # Calculate statistics
    total_pixels = int(change_mask.size)
    affected_pixels = int(np.sum(change_mask > 0))
    change_percentage = round((affected_pixels / total_pixels) * 100.0, 2) if total_pixels > 0 else 0.0

    # Create visualization overlay on the later image
    overlay_rgb = create_change_overlay(l_norm, change_mask, color_rgb=(255, 30, 30), alpha=0.6)

    # Difference visualization (normalized 0-255 uint8)
    diff_vis = normalize_to_uint8(diff_magnitude)

    duration = round(time.time() - start_time, 3)

    return {
        "success": True,
        "method": "RGB_DIFFERENCE",
        "threshold": float(threshold),
        "total_pixels": total_pixels,
        "affected_pixels": affected_pixels,
        "change_percentage": change_percentage,
        "processing_duration_sec": duration,
        "aligned_early": normalize_to_uint8(e_norm),
        "aligned_late": normalize_to_uint8(l_norm),
        "diff_image": diff_vis,
        "change_mask": change_mask.astype(np.uint8) * 255,
        "overlay_image": overlay_rgb,
        "resized": was_resized,
        "message": align_msg
    }


def compute_ndvi(multispectral_arr: np.ndarray, nir_idx: int = 3, red_idx: int = 0) -> Tuple[Optional[np.ndarray], str]:
    """
    Calculates Normalized Difference Vegetation Index (NDVI):
        NDVI = (NIR - Red) / (NIR + Red)
    Safely handles zero denominators and invalid pixels.
    """
    if multispectral_arr is None or multispectral_arr.ndim < 3:
        return None, "Invalid array dimensions for multispectral data."

    num_channels = multispectral_arr.shape[2]
    if num_channels <= max(nir_idx, red_idx):
        return None, (
            f"Image has {num_channels} channels. NIR band (index {nir_idx}) "
            f"or Red band (index {red_idx}) is not available."
        )

    nir = multispectral_arr[:, :, nir_idx].astype(np.float32)
    red = multispectral_arr[:, :, red_idx].astype(np.float32)

    numerator = nir - red
    denominator = nir + red

    # Safe division avoiding zero or near-zero denominators
    epsilon = 1e-6
    valid_mask = np.abs(denominator) > epsilon
    
    ndvi = np.zeros_like(numerator, dtype=np.float32)
    ndvi[valid_mask] = numerator[valid_mask] / denominator[valid_mask]

    # Clip valid NDVI values to [-1.0, 1.0]
    ndvi = np.clip(ndvi, -1.0, 1.0)
    ndvi[~valid_mask] = 0.0

    return ndvi, "NDVI calculated successfully."


def detect_ndvi_change(
    img_early: np.ndarray,
    img_late: np.ndarray,
    ndvi_drop_threshold: float = 0.20,
    nir_band_idx: int = 3,
    red_band_idx: int = 0,
    filter_noise: bool = True,
    allow_resize: bool = True
) -> Dict[str, Any]:
    """
    APPROACH B: Multispectral Vegetation Index (NDVI) Change Detection
    Calculates NDVI drop between two multispectral acquisitions.
    
    Vegetation loss condition:
        dNDVI = NDVI_earlier - NDVI_later > ndvi_drop_threshold
    """
    start_time = time.time()

    # Align images if dimensions differ
    early, late, was_resized, align_msg = align_or_resize_images(img_early, img_late, allow_resize=allow_resize)
    if early is None or late is None:
        return {"success": False, "error": align_msg}

    # Verify multispectral channels
    c1 = early.shape[2] if early.ndim >= 3 else 1
    c2 = late.shape[2] if late.ndim >= 3 else 1

    if c1 < 4 or c2 < 4:
        return {
            "success": False,
            "error": (
                f"True NIR-based NDVI requires multispectral imagery with at least 4 bands "
                f"(Red and Near-Infrared). The provided images have {c1} and {c2} channels. "
                "Standard 3-band RGB cannot compute true satellite NDVI. "
                "Please use RGB Difference mode or provide 4-band GeoTIFF imagery."
            ),
            "channels_found": (c1, c2)
        }

    # Calculate NDVI for earlier image
    ndvi_early, msg_early = compute_ndvi(early, nir_idx=nir_band_idx, red_idx=red_band_idx)
    if ndvi_early is None:
        return {"success": False, "error": f"Earlier image: {msg_early}"}

    # Calculate NDVI for later image
    ndvi_late, msg_late = compute_ndvi(late, nir_idx=nir_band_idx, red_idx=red_band_idx)
    if ndvi_late is None:
        return {"success": False, "error": f"Later image: {msg_late}"}

    # dNDVI = earlier vegetation index - later vegetation index
    # Positive values mean vegetation reduction / canopy loss
    dndvi = ndvi_early - ndvi_late

    # Flag pixels where vegetation drop exceeds threshold
    raw_mask = (dndvi >= float(ndvi_drop_threshold))

    # Noise filter
    if filter_noise:
        change_mask = apply_noise_filter(raw_mask)
    else:
        change_mask = raw_mask

    total_pixels = int(change_mask.size)
    affected_pixels = int(np.sum(change_mask > 0))
    change_percentage = round((affected_pixels / total_pixels) * 100.0, 2) if total_pixels > 0 else 0.0

    # Base RGB for visualization
    e_rgb = normalize_to_uint8(early[:, :, :3])
    l_rgb = normalize_to_uint8(late[:, :, :3])
    overlay_rgb = create_change_overlay(l_rgb, change_mask, color_rgb=(230, 40, 40), alpha=0.6)

    # Convert dNDVI to grayscale display (normalized -1 to 1 -> 0 to 255)
    dndvi_scaled = np.clip((dndvi + 1.0) / 2.0 * 255.0, 0, 255).astype(np.uint8)

    duration = round(time.time() - start_time, 3)

    return {
        "success": True,
        "method": "NDVI_CHANGE",
        "threshold": float(ndvi_drop_threshold),
        "total_pixels": total_pixels,
        "affected_pixels": affected_pixels,
        "change_percentage": change_percentage,
        "processing_duration_sec": duration,
        "aligned_early": e_rgb,
        "aligned_late": l_rgb,
        "diff_image": dndvi_scaled,
        "change_mask": change_mask.astype(np.uint8) * 255,
        "overlay_image": overlay_rgb,
        "ndvi_early": ndvi_early,
        "ndvi_late": ndvi_late,
        "resized": was_resized,
        "message": "NDVI change analysis completed successfully."
    }
