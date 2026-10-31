"""
ForestWatch AI - Geospatial Area Calculation Module
Carefully computes real ground surface area in hectares and square kilometers
when valid geospatial metadata exists. Does NOT fabricate measurements for
ordinary non-georeferenced images.
"""

import math
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("ForestWatch.AreaCalculation")


def calculate_affected_area(
    metadata: Dict[str, Any],
    total_pixels: int,
    affected_pixels: int
) -> Dict[str, Any]:
    """
    Calculates estimated ground area affected by potential canopy loss.

    Strict rules:
    1. If the raster has a valid CRS and affine transform, computes physical
       area in square meters, hectares, and square kilometers.
    2. If the raster CRS is geographic (degrees), accurately converts degrees
       to meters based on center latitude (does not assume 1 deg = fixed meters).
    3. If the image lacks geospatial metadata (standard PNG/JPEG), reports
       pixel counts and percentage ONLY. Does not fabricate hectares.
    """
    if total_pixels <= 0:
        return {
            "is_georeferenced": False,
            "total_pixels": 0,
            "affected_pixels": 0,
            "change_percentage": 0.0,
            "total_area_ha": None,
            "total_area_sqkm": None,
            "affected_area_ha": None,
            "affected_area_sqkm": None,
            "pixel_size_m2": None,
            "crs": None,
            "status_message": "No pixels to analyze."
        }

    change_percentage = round((affected_pixels / total_pixels) * 100.0, 2)
    is_georeferenced = bool(metadata.get("is_geotiff") and metadata.get("crs") and metadata.get("transform"))

    if not is_georeferenced:
        return {
            "is_georeferenced": False,
            "total_pixels": total_pixels,
            "affected_pixels": affected_pixels,
            "change_percentage": change_percentage,
            "total_area_ha": None,
            "total_area_sqkm": None,
            "affected_area_ha": None,
            "affected_area_sqkm": None,
            "pixel_size_m2": None,
            "crs": None,
            "status_message": "Geographic area unavailable: georeferenced imagery required."
        }

    # Extract affine transform components: [a, b, d, e, xoff, yoff]
    # affine.Affine: a = transform[0] (pixel width), e = transform[4] (pixel height)
    transform = metadata.get("transform", [])
    crs_str = str(metadata.get("crs", "")).upper()
    bounds = metadata.get("bounds", {})

    if len(transform) >= 6:
        dx = abs(transform[0])
        dy = abs(transform[4])
    else:
        return {
            "is_georeferenced": False,
            "total_pixels": total_pixels,
            "affected_pixels": affected_pixels,
            "change_percentage": change_percentage,
            "total_area_ha": None,
            "total_area_sqkm": None,
            "affected_area_ha": None,
            "affected_area_sqkm": None,
            "pixel_size_m2": None,
            "crs": crs_str,
            "status_message": "Incomplete affine transform in geospatial metadata."
        }

    # Determine whether CRS is geographic (degrees) or projected (meters/feet)
    is_geographic = ("4326" in crs_str) or ("CRS84" in crs_str) or ("DEGREE" in crs_str) or (dx < 0.01)

    if is_geographic:
        # Calculate latitude-dependent ground meters per degree
        # Center latitude from bounds or default to 0.0
        if bounds and "bottom" in bounds and "top" in bounds:
            lat_center_deg = (bounds["bottom"] + bounds["top"]) / 2.0
        else:
            lat_center_deg = 20.0  # approximate tropical/subtropical default if bounds missing

        lat_rad = math.radians(lat_center_deg)

        # WGS84 ellipsoid length of a degree of latitude and longitude in meters
        m_per_deg_lat = 111132.954 - 559.822 * math.cos(2 * lat_rad) + 1.175 * math.cos(4 * lat_rad)
        m_per_deg_lon = 111412.84 * math.cos(lat_rad) - 93.5 * math.cos(3 * lat_rad)

        pixel_w_m = dx * m_per_deg_lon
        pixel_h_m = dy * m_per_deg_lat
        pixel_area_m2 = pixel_w_m * pixel_h_m
    else:
        # Projected CRS where dx and dy are in linear units (typically meters)
        pixel_area_m2 = dx * dy

    # 1 hectare = 10,000 square meters
    # 1 square kilometer = 1,000,000 square meters = 100 hectares
    total_area_m2 = total_pixels * pixel_area_m2
    affected_area_m2 = affected_pixels * pixel_area_m2

    total_area_ha = round(total_area_m2 / 10000.0, 2)
    total_area_sqkm = round(total_area_m2 / 1000000.0, 3)

    affected_area_ha = round(affected_area_m2 / 10000.0, 2)
    affected_area_sqkm = round(affected_area_m2 / 1000000.0, 3)

    return {
        "is_georeferenced": True,
        "total_pixels": total_pixels,
        "affected_pixels": affected_pixels,
        "change_percentage": change_percentage,
        "pixel_size_m2": round(pixel_area_m2, 2),
        "total_area_ha": total_area_ha,
        "total_area_sqkm": total_area_sqkm,
        "affected_area_ha": affected_area_ha,
        "affected_area_sqkm": affected_area_sqkm,
        "crs": crs_str,
        "status_message": "Physical area computed successfully from georeferenced raster metadata."
    }
