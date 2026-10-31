"""
Test Suite: Forest-Change Detection and Image Processing
Verifies image loading, dimension validation, NDVI calculation,
zero-division handling, thresholding, and change-mask generation.
"""

import pytest
import numpy as np
from PIL import Image
import io

from modules.image_processing import (
    validate_image_file,
    load_image_as_array,
    align_or_resize_images,
    normalize_to_uint8
)
from modules.change_detection import (
    detect_rgb_difference,
    compute_ndvi,
    detect_ndvi_change,
    apply_noise_filter
)


def test_valid_image_loading():
    """1. Tests loading a valid in-memory PNG image."""
    arr = np.ones((64, 64, 3), dtype=np.uint8) * 128
    buf = io.BytesIO()
    Image.fromarray(arr).save(buf, format="PNG")
    buf.seek(0)

    is_valid, msg, meta = validate_image_file(buf)
    assert is_valid is True
    assert meta["width"] == 64
    assert meta["height"] == 64

    loaded_arr, loaded_meta = load_image_as_array(buf)
    assert loaded_arr is not None
    assert loaded_arr.shape == (64, 64, 3)


def test_invalid_image_handling():
    """2. Tests handling of corrupted / invalid image buffers."""
    corrupted_data = b"This is not a real image binary file."
    is_valid, msg, meta = validate_image_file(corrupted_data)
    assert is_valid is False
    assert "Invalid" in msg or "unreadable" in msg

    arr, meta = load_image_as_array(corrupted_data)
    assert arr is None
    assert "error" in meta


def test_image_dimension_validation_and_alignment():
    """3. Tests image dimension checking and automatic resizing."""
    img_early = np.zeros((100, 100, 3), dtype=np.float32)
    img_late = np.zeros((50, 50, 3), dtype=np.float32)

    # With allow_resize=True
    e, l, resized, msg = align_or_resize_images(img_early, img_late, allow_resize=True)
    assert resized is True
    assert l.shape == img_early.shape

    # With allow_resize=False
    e, l, resized, msg = align_or_resize_images(img_early, img_late, allow_resize=False)
    assert resized is False
    assert "mismatch" in msg


def test_image_difference_calculation():
    """4. Tests RGB difference magnitude and percentage."""
    # Identical images -> 0% change
    img1 = np.ones((50, 50, 3), dtype=np.float32) * 100.0
    img2 = np.ones((50, 50, 3), dtype=np.float32) * 100.0

    res = detect_rgb_difference(img1, img2, threshold=20.0, filter_noise=False)
    assert res["success"] is True
    assert res["affected_pixels"] == 0
    assert res["change_percentage"] == 0.0

    # Half changed
    img2[:25, :, :] = 255.0
    res_changed = detect_rgb_difference(img1, img2, threshold=20.0, filter_noise=False)
    assert res_changed["success"] is True
    assert res_changed["change_percentage"] == 50.0


def test_threshold_behavior():
    """5. Tests sensitivity threshold variation."""
    img1 = np.ones((40, 40, 3), dtype=np.float32) * 50.0
    img2 = np.ones((40, 40, 3), dtype=np.float32) * 85.0  # diff = 35 per channel, Euclidean distance ~ 60.62

    # Threshold 20 (below Euclidean distance ~60.62) -> should flag all pixels
    res_low = detect_rgb_difference(img1, img2, threshold=20.0, filter_noise=False)
    assert res_low["change_percentage"] == 100.0

    # Threshold 70 (above Euclidean distance ~60.62) -> should flag 0 pixels
    res_high = detect_rgb_difference(img1, img2, threshold=70.0, filter_noise=False)
    assert res_high["change_percentage"] == 0.0


def test_ndvi_calculation_and_zero_division():
    """6 & 7. Tests NDVI calculation and zero-denominator safety."""
    # Healthy vegetation: NIR=200, Red=40 -> NDVI = (200-40)/(200+40) = 160/240 = 0.667
    ms_arr = np.zeros((10, 10, 4), dtype=np.float32)
    ms_arr[:, :, 0] = 40.0   # Red
    ms_arr[:, :, 3] = 200.0  # NIR

    ndvi, msg = compute_ndvi(ms_arr, nir_idx=3, red_idx=0)
    assert ndvi is not None
    assert np.allclose(ndvi, 0.6666667, atol=1e-3)

    # Division by zero: NIR=0, Red=0
    ms_zero = np.zeros((10, 10, 4), dtype=np.float32)
    ndvi_zero, msg_zero = compute_ndvi(ms_zero, nir_idx=3, red_idx=0)
    assert ndvi_zero is not None
    # Must be safely zero, no NaN or crash
    assert not np.isnan(ndvi_zero).any()
    assert np.all(ndvi_zero == 0.0)


def test_bitemporal_ndvi_change_detection():
    """8. Tests NDVI change detection between two periods."""
    early_arr = np.zeros((30, 30, 4), dtype=np.float32)
    early_arr[:, :, 0] = 30.0   # Red
    early_arr[:, :, 3] = 220.0  # High NIR

    late_arr = early_arr.copy()
    # Simulate canopy clearance in top half (high red, low NIR)
    late_arr[:15, :, 0] = 160.0  # Exposed soil Red
    late_arr[:15, :, 3] = 40.0   # Dropped NIR

    res = detect_ndvi_change(early_arr, late_arr, ndvi_drop_threshold=0.20, filter_noise=False)
    assert res["success"] is True
    assert res["change_percentage"] == 50.0
    assert "dndvi" is not None
