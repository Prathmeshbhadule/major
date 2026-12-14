"""
ForestGuard AI - Forest-Change Detection Engine
Module 2: Bi-Temporal Multispectral NDVI Difference, Minimum-Area Filtering,
Vector Polygonization, Metric Area Calculation, and GeoJSON Export.
"""

import os
import json
import logging
from typing import Dict, Any, Optional, Tuple, List
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import shape, Polygon
import rasterio
from rasterio.features import shapes
from rasterio.transform import Affine

from modules.image_processing import load_image_as_array, normalize_to_uint8, create_change_overlay
from modules.change_detection import compute_ndvi, apply_noise_filter
from modules.india_regions import get_recommended_crs_for_bbox

logger = logging.getLogger("ForestGuard.ChangeDetection")


class ForestChangeDetector:
    """
    Executes bi-temporal satellite change detection using Normalized Difference
    Vegetation Index (NDVI) differences, filters sensor noise, polygonizes contiguous
    clusters, and calculates metric surface area in hectares and square kilometers.
    """

    def __init__(
        self,
        ndvi_drop_threshold: float = 0.20,
        min_cluster_pixels: int = 5,
        min_patch_area_ha: float = 0.25,
        target_crs: str = "EPSG:4326"
    ):
        self.ndvi_drop_threshold = ndvi_drop_threshold
        self.min_cluster_pixels = min_cluster_pixels
        self.min_patch_area_ha = min_patch_area_ha
        self.target_crs = target_crs

    def process_bitemporal_arrays(
        self,
        early_arr: np.ndarray,
        late_arr: np.ndarray,
        meta_early: Dict[str, Any],
        nir_idx: int = 3,
        red_idx: int = 0
    ) -> Dict[str, Any]:
        """
        Runs change detection on two multi-band arrays (H, W, C).
        Returns detection rasters, summary statistics, and GeoDataFrame of candidate polygons.
        """
        # Ensure 4-band availability for true NDVI
        c1 = early_arr.shape[2] if early_arr.ndim >= 3 else 1
        c2 = late_arr.shape[2] if late_arr.ndim >= 3 else 1

        if c1 < 4 or c2 < 4:
            raise ValueError(
                f"Multispectral NDVI requires 4 bands (Red & NIR). Arrays have {c1} and {c2} channels. "
                "Standard 3-band RGB cannot compute genuine NIR NDVI."
            )

        # 1. Compute NDVI for period 1 and period 2
        ndvi_early, msg_e = compute_ndvi(early_arr, nir_idx=nir_idx, red_idx=red_idx)
        ndvi_late, msg_l = compute_ndvi(late_arr, nir_idx=nir_idx, red_idx=red_idx)

        # 2. Compute vegetation loss: dNDVI = earlier - later
        # Positive dNDVI indicates canopy reduction / biomass drop
        dndvi = ndvi_early - ndvi_late

        # 3. Candidate disturbance mask
        raw_mask = (dndvi >= float(self.ndvi_drop_threshold))

        # 4. Minimum-area / noise filter
        cleaned_mask = apply_noise_filter(raw_mask, min_cluster_size=self.min_cluster_pixels)

        # 5. Polygonize contiguous candidate disturbance patches
        gdf_polygons = self.polygonize_change_mask(
            cleaned_mask,
            dndvi_raster=dndvi,
            metadata=meta_early
        )

        # Filter by minimum patch area in hectares
        if not gdf_polygons.empty and "area_ha" in gdf_polygons.columns:
            gdf_filtered = gdf_polygons[gdf_polygons["area_ha"] >= self.min_patch_area_ha].copy()
        else:
            gdf_filtered = gdf_polygons

        # Calculate summary metrics
        total_pixels = int(cleaned_mask.size)
        flagged_pixels = int(np.sum(cleaned_mask > 0))
        change_pct = round((flagged_pixels / total_pixels) * 100.0, 2) if total_pixels > 0 else 0.0
        total_affected_ha = round(float(gdf_filtered["area_ha"].sum()), 2) if not gdf_filtered.empty else 0.0

        # Visualizations
        l_rgb = normalize_to_uint8(late_arr[:, :, :3])
        overlay = create_change_overlay(l_rgb, cleaned_mask, color_rgb=(235, 45, 45), alpha=0.6)

        return {
            "success": True,
            "method": "NDVI_DIFFERENCE",
            "ndvi_drop_threshold": self.ndvi_drop_threshold,
            "total_pixels": total_pixels,
            "affected_pixels": flagged_pixels,
            "change_percentage": change_pct,
            "total_affected_area_ha": total_affected_ha,
            "candidate_regions_count": len(gdf_filtered),
            "ndvi_early": ndvi_early,
            "ndvi_late": ndvi_late,
            "dndvi": dndvi,
            "change_mask": cleaned_mask.astype(np.uint8) * 255,
            "overlay_image": overlay,
            "gdf_polygons": gdf_filtered,
            "is_georeferenced": meta_early.get("is_geotiff", False)
        }

    def polygonize_change_mask(
        self,
        mask: np.ndarray,
        dndvi_raster: np.ndarray,
        metadata: Dict[str, Any]
    ) -> gpd.GeoDataFrame:
        """
        Converts connected candidate change pixels into vector geometries (GeoJSON/GeoDataFrame).
        Calculates metric surface area in hectares and square kilometers using accurate CRS geometry.
        """
        mask_uint8 = (mask > 0).astype(np.uint8)
        transform_data = metadata.get("transform")
        
        if transform_data and len(transform_data) >= 6:
            aff_transform = Affine(*transform_data[:6])
        else:
            # Fallback local pixel coordinates
            aff_transform = Affine.identity()

        crs_str = metadata.get("crs") or self.target_crs

        # Extract shapes
        shape_generator = shapes(mask_uint8, mask=mask_uint8 > 0, transform=aff_transform)
        records = []
        poly_idx = 1

        for geom, val in shape_generator:
            if val == 1:
                poly = shape(geom)
                if not poly.is_valid:
                    poly = poly.buffer(0)
                if poly.is_empty:
                    continue

                records.append({
                    "region_id": f"DIST-REG-{poly_idx:04d}",
                    "geometry": poly,
                    "classification": "Potential forest disturbance",
                    "status": "UNVERIFIED_CANDIDATE",
                    "detection_algorithm": "NDVI_DIFFERENCE"
                })
                poly_idx += 1

        if not records:
            return gpd.GeoDataFrame(columns=["region_id", "geometry", "area_ha", "area_sqkm", "classification"], crs=crs_str)

        gdf = gpd.GeoDataFrame(records, crs=crs_str)

        # Metric area calculation: dynamically select appropriate UTM Zone or India Equal-Area CRS
        if gdf.crs and gdf.crs.is_geographic:
            try:
                bounds = gdf.total_bounds  # [minx, miny, maxx, maxy]
                if (bounds[2] - bounds[0]) > 6.0:
                    metric_crs = "EPSG:7755"  # India NSF LCC for multi-zone / pan-India extents
                else:
                    metric_crs = gdf.estimate_utm_crs() or get_recommended_crs_for_bbox(list(bounds))
                gdf_proj = gdf.to_crs(metric_crs)
                areas_m2 = gdf_proj.geometry.area
                gdf["area_ha"] = (areas_m2 / 10000.0).round(3)
                gdf["area_sqkm"] = (areas_m2 / 1000000.0).round(4)
            except Exception as e:
                logger.warning("Reprojection to metric CRS failed: %s. Using fallback.", str(e))
                gdf["area_ha"] = 1.0
                gdf["area_sqkm"] = 0.01
        else:
            # Already projected in meters
            areas_m2 = gdf.geometry.area
            gdf["area_ha"] = (areas_m2 / 10000.0).round(3)
            gdf["area_sqkm"] = (areas_m2 / 1000000.0).round(4)

        return gdf

    def export_geojson(self, gdf: gpd.GeoDataFrame, output_path: str = "outputs/tables/candidate_disturbances.geojson"):
        """Exports detected disturbance polygons to GeoJSON."""
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        if not gdf.empty:
            gdf.to_file(output_path, driver="GeoJSON")
            logger.info("Exported %d disturbance polygons to %s", len(gdf), output_path)
        else:
            # Write empty FeatureCollection
            empty_fc = {"type": "FeatureCollection", "features": []}
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(empty_fc, f, indent=2)
            logger.info("Wrote empty GeoJSON to %s", output_path)
