"""
ForestGuard AI - Protected-Area Overlay & Encroachment Screening Module
Module 4: Boundary Ingestion (WDPA / Protected Planet Format & Live GEE WDPA),
Geometry Reprojection, Spatial Overlay Intersection, and Inside/Outside Area Partitioning.
"""

import os
import logging
from typing import Dict, Any, Optional, List
import pandas as pd
import geopandas as gpd
from shapely.geometry import box

logger = logging.getLogger("ForestGuard.ProtectedArea")


class ProtectedAreaScreeningEngine:
    """
    Manages protected-area perimeters across India (or any configured AOI),
    reprojects geospatial geometries, and performs spatial intersection analysis
    against candidate disturbance polygons.
    """

    def __init__(
        self,
        boundary_path: str = "data/reference/protected_areas.geojson",
        bbox: Optional[List[float]] = None,
        region_name: str = "Configured Study Area",
        gee_client: Any = None
    ):
        self.boundary_path = boundary_path
        self.bbox = bbox or [77.1500, 21.4000, 77.2500, 21.5000]
        self.region_name = region_name
        self.gee_client = gee_client
        self.protected_gdf = None
        self._load_or_generate_boundaries()

    def _load_or_generate_boundaries(self):
        """
        Loads protected-area boundaries in priority order:
        1. Live WDPA India polygons from Google Earth Engine if authenticated & bbox provided.
        2. Existing local GeoJSON/Shapefile (e.g., India-wide WDPA GeoJSON).
        3. Dynamic placeholder core/buffer zones around the active bbox.
        """
        if self.gee_client is not None and getattr(self.gee_client, "is_authenticated", False):
            ok, msg, gdf_live = self.gee_client.fetch_wdpa_protected_areas_gee(
                self.bbox,
                output_path=self.boundary_path
            )
            if ok and not gdf_live.empty:
                self.protected_gdf = gdf_live
                logger.info("Loaded %d live WDPA protected areas from GEE.", len(gdf_live))
                return
            elif ok and gdf_live.empty:
                logger.info("No WDPA polygons intersect AOI; checking local boundary file or fallback.")

        if os.path.exists(self.boundary_path):
            try:
                loaded = gpd.read_file(self.boundary_path)
                if not loaded.empty:
                    # If the file is pan-India or matches our bbox, keep intersecting features (or all if large)
                    self.protected_gdf = loaded
                    logger.info("Loaded %d protected-area boundaries from %s", len(loaded), self.boundary_path)
                    return
            except Exception as e:
                logger.warning("Error loading %s: %s", self.boundary_path, str(e))

        # Dynamic fallback placeholder boundaries centered on active bbox
        os.makedirs(os.path.dirname(self.boundary_path), exist_ok=True)
        min_lon, min_lat, max_lon, max_lat = self.bbox
        dx = max_lon - min_lon
        dy = max_lat - min_lat

        core_geom = box(min_lon + 0.15 * dx, min_lat + 0.15 * dy, max_lon - 0.10 * dx, max_lat - 0.15 * dy)
        buffer_geom = box(min_lon, min_lat, max_lon, max_lat)

        records = [
            {
                "pa_id": "WDPA-IN-PLACEHOLDER-CORE",
                "name": f"{self.region_name} - Core Conservation Zone (Placeholder)",
                "designation": "National Park / Sanctuary Core",
                "iucn_category": "II",
                "legal_status": "Designated Protected Area (Placeholder until WDPA boundary verified)",
                "governance": "State Forest Department",
                "geometry": core_geom,
                "is_core": True,
                "weight": 1.0
            },
            {
                "pa_id": "WDPA-IN-PLACEHOLDER-BUF",
                "name": f"{self.region_name} - Eco-Sensitive Buffer (Placeholder)",
                "designation": "Eco-Sensitive Buffer Zone",
                "iucn_category": "VI",
                "legal_status": "Regulated Multiple-Use Buffer (Placeholder)",
                "governance": "Joint Forest Management / Revenue Department",
                "geometry": buffer_geom,
                "is_core": False,
                "weight": 0.5
            }
        ]

        self.protected_gdf = gpd.GeoDataFrame(records, crs="EPSG:4326")
        self.protected_gdf.to_file(self.boundary_path, driver="GeoJSON")
        logger.info("Generated fallback protected-area reference at %s", self.boundary_path)

    def intersect_disturbances(
        self,
        disturbances_gdf: gpd.GeoDataFrame
    ) -> gpd.GeoDataFrame:
        """
        Intersects candidate disturbance polygons with protected-area boundaries.
        Adds fields:
          - protected_area_intersection: Screening classification
          - pa_name: Name of overlapping protected area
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

        # Ensure expected columns exist even for external WDPA files
        if "is_core" not in protected_matched.columns:
            protected_matched = protected_matched.copy()
            iucn_col = protected_matched.get("iucn_category", protected_matched.get("IUCN_CAT", pd.Series(["II"] * len(protected_matched))))
            protected_matched["is_core"] = iucn_col.astype(str).isin(["Ia", "Ib", "II", "IV"])
        if "name" not in protected_matched.columns:
            protected_matched = protected_matched.copy()
            protected_matched["name"] = protected_matched.get("NAME", "Protected Area")
        if "designation" not in protected_matched.columns:
            protected_matched = protected_matched.copy()
            protected_matched["designation"] = protected_matched.get("DESIG_ENG", "Protected Area")

        try:
            # Sort so core habitats take precedence over overlapping buffers during deduplication
            protected_sorted = protected_matched.sort_values(by="is_core", ascending=False)
            joined = gpd.sjoin(
                disturbances_gdf,
                protected_sorted[["name", "designation", "is_core", "geometry"]],
                how="left",
                predicate="intersects"
            )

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

            if "index_right" in joined.columns:
                joined = joined.drop(columns=["index_right"])

            joined = joined.sort_values(by="is_core", ascending=False, na_position="last").drop_duplicates(subset=["region_id"])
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
