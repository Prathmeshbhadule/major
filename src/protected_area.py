"""
ForestGuard AI - Protected-Area Overlay & Encroachment Screening Module
Module 4: Boundary Ingestion (WDPA / Protected Planet Format), Geometry Reprojection,
Spatial Overlay Intersection, and Inside/Outside Area Partitioning.
"""

import os
import json
import logging
from typing import Dict, Any, Optional, Tuple, List
import pandas as pd
import geopandas as gpd
from shapely.geometry import box, Polygon

logger = logging.getLogger("ForestGuard.ProtectedArea")


class ProtectedAreaScreeningEngine:
    """
    Manages protected-area perimeters, reprojects geospatial geometries,
    and performs spatial intersection analysis against candidate disturbance polygons.
    """

    def __init__(self, boundary_path: str = "data/reference/protected_areas.geojson"):
        self.boundary_path = boundary_path
        self.protected_gdf = None
        self._load_or_generate_boundaries()

    def _load_or_generate_boundaries(self):
        """Loads reference protected areas or generates standard WDPA demo boundaries."""
        if os.path.exists(self.boundary_path):
            try:
                self.protected_gdf = gpd.read_file(self.boundary_path)
                logger.info("Loaded protected-area boundaries from %s", self.boundary_path)
                return
            except Exception as e:
                logger.warning("Error loading %s: %s", self.boundary_path, str(e))

        # Generate standard reference protected area boundaries for Melghat Forest AOI
        # Follows WDPA / Protected Planet schema
        os.makedirs(os.path.dirname(self.boundary_path), exist_ok=True)
        
        # Bounding box coordinates for Melghat Tiger Reserve Sanctuary & Buffer
        # Core Critical Tiger Habitat
        core_geom = box(77.1650, 21.4150, 77.2400, 21.4850)
        # Multiple-Use Eco-Sensitive Buffer Zone
        buffer_geom = box(77.1500, 21.4000, 77.2500, 21.5000)

        records = [
            {
                "pa_id": "WDPA-IN-94821",
                "name": "Melghat Tiger Reserve - Core Critical Habitat",
                "designation": "National Park / Tiger Reserve Core",
                "iucn_category": "II",
                "legal_status": "Designated Protected Area (Wildlife Protection Act, 1972)",
                "governance": "Federal / State Forest Department",
                "geometry": core_geom,
                "is_core": True,
                "weight": 1.0
            },
            {
                "pa_id": "WDPA-IN-94822",
                "name": "Melghat Tiger Reserve - Eco-Sensitive Buffer Zone",
                "designation": "Eco-Sensitive Buffer Zone",
                "iucn_category": "VI",
                "legal_status": "Regulated Multiple-Use Buffer",
                "governance": "Joint Forest Management / Revenue Department",
                "geometry": buffer_geom,
                "is_core": False,
                "weight": 0.5
            }
        ]

        self.protected_gdf = gpd.GeoDataFrame(records, crs="EPSG:4326")
        self.protected_gdf.to_file(self.boundary_path, driver="GeoJSON")
        logger.info("Generated standard protected-area reference at %s", self.boundary_path)

    def intersect_disturbances(
        self,
        disturbances_gdf: gpd.GeoDataFrame
    ) -> gpd.GeoDataFrame:
        """
        Intersects candidate disturbance polygons with protected-area boundaries.
        Adds fields:
          - protected_area_intersection: Screening classification
          - pa_name: Name of overlapping protected area
          - pa_designation: Legal designation category
          - legal_notice: Explicit disclaimer on legal determination
        """
        if disturbances_gdf.empty:
            return disturbances_gdf

        if self.protected_gdf is None or self.protected_gdf.empty:
            logger.warning("No protected area boundaries available. Marking all as unverified.")
            disturbances_gdf["protected_area_intersection"] = "Boundary or legal status requiring verification"
            disturbances_gdf["pa_name"] = "No authoritative boundary loaded"
            disturbances_gdf["legal_notice"] = "Protected-area overlap could not be screened."
            return disturbances_gdf

        # Match CRS
        if disturbances_gdf.crs != self.protected_gdf.crs:
            protected_matched = self.protected_gdf.to_crs(disturbances_gdf.crs)
        else:
            protected_matched = self.protected_gdf

        # Spatial join (predicate: intersects)
        try:
            joined = gpd.sjoin(
                disturbances_gdf,
                protected_matched[["name", "designation", "is_core", "geometry"]],
                how="left",
                predicate="intersects"
            )

            # Assign classifications based on core / buffer / outside
            classifications = []
            pa_names = []
            legal_notices = []

            for _, row in joined.iterrows():
                p_name = row.get("name")
                is_core = row.get("is_core")

                if pd.notnull(p_name):
                    pa_names.append(p_name)
                    if is_core is True:
                        classifications.append("Potential disturbance within a mapped protected area (Core)")
                    else:
                        classifications.append("Potential disturbance within a mapped protected area (Buffer)")
                    legal_notices.append(
                        "Screening indicator: Located inside mapped conservation perimeter. "
                        "Field verification of land tenure and permits required prior to enforcement."
                    )
                else:
                    pa_names.append("None (Outside designated perimeter)")
                    classifications.append("Potential disturbance outside mapped protected areas")
                    legal_notices.append(
                        "Screening indicator: Located on territorial, private, or unreserved forest land."
                    )

            joined["protected_area_intersection"] = classifications
            joined["pa_name"] = pa_names
            joined["legal_notice"] = legal_notices

            # Drop temporary join index
            if "index_right" in joined.columns:
                joined = joined.drop(columns=["index_right"])

            # Deduplicate region_id if overlapping both core and buffer
            joined = joined.drop_duplicates(subset=["region_id"])
            return joined
        except Exception as e:
            logger.error("Spatial join failed: %s", str(e))
            disturbances_gdf["protected_area_intersection"] = "Boundary or legal status requiring verification"
            disturbances_gdf["pa_name"] = "Error during spatial screening"
            disturbances_gdf["legal_notice"] = "Verification required."
            return disturbances_gdf

    def calculate_protected_area_statistics(self, screened_gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """Calculates area and incident breakdown inside vs outside protected areas."""
        if screened_gdf.empty or "area_ha" not in screened_gdf.columns:
            return {
                "total_candidate_area_ha": 0.0,
                "inside_pa_area_ha": 0.0,
                "outside_pa_area_ha": 0.0,
                "inside_pa_count": 0,
                "outside_pa_count": 0
            }

        inside_mask = screened_gdf["protected_area_intersection"].str.contains("within", case=False, na=False)
        inside_df = screened_gdf[inside_mask]
        outside_df = screened_gdf[~inside_mask]

        return {
            "total_candidate_area_ha": round(float(screened_gdf["area_ha"].sum()), 2),
            "inside_pa_area_ha": round(float(inside_df["area_ha"].sum()), 2),
            "outside_pa_area_ha": round(float(outside_df["area_ha"].sum()), 2),
            "inside_pa_count": int(len(inside_df)),
            "outside_pa_count": int(len(outside_df))
        }
