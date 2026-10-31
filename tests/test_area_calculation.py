"""
Test Suite: Geospatial Area Calculation
Verifies CRS inspection, pixel size scaling, projected/geographic area calculation,
and area-unavailable behavior for unreferenced ordinary images.
"""

import pytest
from modules.area_calculation import calculate_affected_area


def test_area_calculation_with_valid_geospatial_metadata():
    """Tests area calculation on projected GeoTIFF metadata (10m pixel size)."""
    # 10m x 10m pixel = 100 m^2 per pixel
    metadata = {
        "is_geotiff": True,
        "crs": "EPSG:32643",  # Projected UTM
        "transform": [10.0, 0.0, 500000.0, 0.0, -10.0, 2300000.0],
        "bounds": {"left": 500000, "bottom": 2290000, "right": 510000, "top": 2300000}
    }

    # 10,000 affected pixels = 10,000 * 100 m^2 = 1,000,000 m^2 = 100 ha = 1.0 sq km
    res = calculate_affected_area(
        metadata=metadata,
        total_pixels=100000,
        affected_pixels=10000
    )

    assert res["is_georeferenced"] is True
    assert res["change_percentage"] == 10.0
    assert res["affected_area_ha"] == 100.0
    assert res["affected_area_sqkm"] == 1.0
    assert res["pixel_size_m2"] == 100.0


def test_area_calculation_geographic_crs():
    """Tests area calculation with geographic degrees (EPSG:4326)."""
    # At ~21.4 degrees latitude, 0.00009 degrees ~ 10 meters
    metadata = {
        "is_geotiff": True,
        "crs": "EPSG:4326",
        "transform": [0.00009, 0.0, 77.18, 0.0, -0.00009, 21.47],
        "bounds": {"left": 77.18, "bottom": 21.42, "right": 77.22, "top": 21.47}
    }

    res = calculate_affected_area(
        metadata=metadata,
        total_pixels=262144,
        affected_pixels=26214  # ~10%
    )

    assert res["is_georeferenced"] is True
    assert res["affected_area_ha"] is not None
    assert res["affected_area_ha"] > 0.0
    assert res["affected_area_sqkm"] is not None


def test_area_unavailable_for_ordinary_images():
    """Tests that ordinary non-georeferenced images do NOT report fabricated hectares."""
    metadata = {
        "is_geotiff": False,
        "crs": None,
        "transform": None,
        "format": "PNG"
    }

    res = calculate_affected_area(
        metadata=metadata,
        total_pixels=50000,
        affected_pixels=5000
    )

    assert res["is_georeferenced"] is False
    assert res["affected_area_ha"] is None
    assert res["affected_area_sqkm"] is None
    assert res["change_percentage"] == 10.0
    assert "Geographic area unavailable" in res["status_message"]
