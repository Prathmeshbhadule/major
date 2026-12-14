"""
ForestGuard AI - Prevention Prioritization Engine
Module 6: Multi-Criteria Decision Analysis (MCDA), Normalized Weighted Scoring,
Ranked Inspection Table, and Actionable Field Protocol Recommendations.
Works across any geographical region in India via spatial boundary overlays.
"""

import os
import logging
from typing import Dict, Any, Optional, List
import pandas as pd
import geopandas as gpd
import numpy as np

logger = logging.getLogger("ForestGuard.Prevention")


class PreventionPrioritizer:
    """
    Ranks geographical monitoring cells for field inspection and preventive surveillance
    using explainable multi-criteria weighting. Clearly serves as decision support,
    not automatic dispatch.
    """

    def __init__(
        self,
        risk_weight: float = 0.40,
        recent_disturbance_weight: float = 0.30,
        protected_area_weight: float = 0.20,
        accessibility_weight: float = 0.10
    ):
        total = risk_weight + recent_disturbance_weight + protected_area_weight + accessibility_weight
        self.w_risk = risk_weight / total
        self.w_dist = recent_disturbance_weight / total
        self.w_pa = protected_area_weight / total
        self.w_acc = accessibility_weight / total

    def compute_priority_scores(
        self,
        risk_grid_gdf: gpd.GeoDataFrame,
        disturbances_gdf: Optional[gpd.GeoDataFrame] = None,
        protected_gdf: Optional[gpd.GeoDataFrame] = None
    ) -> gpd.GeoDataFrame:
        """
        Calculates normalized composite priority score for each zone:
          Priority Score = w_risk * S_risk + w_dist * S_dist + w_pa * S_pa + w_acc * S_acc
        Uses actual spatial overlay against protected_gdf (no hardcoded coordinates).
        """
        df = risk_grid_gdf.copy()
        n = len(df)
        if n == 0:
            return df

        # 1. Component 1: Predicted Risk Score (already [0, 1])
        s_risk = df["predicted_risk_score"].values if "predicted_risk_score" in df.columns else np.zeros(n)

        # 2. Component 2: Recent Candidate Disturbance Overlap
        recent_dist_ha = np.zeros(n)
        if disturbances_gdf is not None and not disturbances_gdf.empty:
            try:
                dist_matched = disturbances_gdf.to_crs(df.crs) if df.crs and disturbances_gdf.crs != df.crs else disturbances_gdf
                joined = gpd.sjoin(df[["zone_id", "geometry"]], dist_matched[["area_ha", "geometry"]], how="inner", predicate="intersects")
                grouped = joined.groupby("zone_id")["area_ha"].sum()
                for zid, ha in grouped.items():
                    idx = df[df["zone_id"] == zid].index
                    recent_dist_ha[idx] = ha
            except Exception as e:
                logger.warning("Disturbance overlay failed: %s", str(e))

        df["recent_disturbance_ha"] = np.round(recent_dist_ha, 2)
        max_dist = max(float(np.max(recent_dist_ha)), 5.0)
        s_dist = np.clip(recent_dist_ha / max_dist, 0.0, 1.0)

        # 3. Component 3: Protected Area Ecological Weight via spatial intersection
        if protected_gdf is None and os.path.exists("data/reference/protected_areas.geojson"):
            try:
                protected_gdf = gpd.read_file("data/reference/protected_areas.geojson")
            except Exception:
                protected_gdf = None

        s_pa = np.ones(n) * 0.1
        pa_status = ["Outside Designated Sanctuary"] * n

        if protected_gdf is not None and not protected_gdf.empty:
            try:
                pa_matched = protected_gdf.to_crs(df.crs) if df.crs and protected_gdf.crs != df.crs else protected_gdf.copy()
                if "is_core" not in pa_matched.columns:
                    pa_matched["is_core"] = True
                pa_sorted = pa_matched.sort_values(by="is_core", ascending=False)
                pa_join = gpd.sjoin(
                    df[["zone_id", "geometry"]],
                    pa_sorted[["is_core", "geometry"]],
                    how="left",
                    predicate="intersects"
                ).sort_values(by=["zone_id", "is_core"], ascending=[True, False]).drop_duplicates(subset=["zone_id"])

                pa_map = dict(zip(pa_join["zone_id"], pa_join["is_core"]))
                for i, zid in enumerate(df["zone_id"]):
                    val = pa_map.get(zid)
                    if pd.notnull(val):
                        if bool(val):
                            pa_status[i] = "Core Critical Habitat"
                            s_pa[i] = 1.0
                        else:
                            pa_status[i] = "Regulated Buffer Zone"
                            s_pa[i] = 0.5
            except Exception as e:
                logger.warning("Protected area spatial join in prioritization failed: %s", str(e))

        df["protected_area_overlap"] = pa_status

        # 4. Component 4: Accessibility / Perimeter Exposure Proxy (normalized to active AOI bounds)
        min_lon = float(df["centroid_lon"].min())
        max_lon = float(df["centroid_lon"].max())
        min_lat = float(df["centroid_lat"].min())
        max_lat = float(df["centroid_lat"].max())
        lon_span = max(max_lon - min_lon, 1e-6)
        lat_span = max(max_lat - min_lat, 1e-6)

        # Cells closer to AOI perimeter / approach corridor receive higher accessibility exposure
        norm_lon = (df["centroid_lon"] - min_lon) / lon_span
        norm_lat = (df["centroid_lat"] - min_lat) / lat_span
        edge_proximity = np.maximum(np.abs(norm_lon - 0.5), np.abs(norm_lat - 0.5)) * 2.0
        s_acc = np.clip(0.2 + 0.7 * edge_proximity, 0.1, 0.9)

        # Composite Multi-Criteria Priority Score
        priority_score = (
            self.w_risk * s_risk +
            self.w_dist * s_dist +
            self.w_pa * s_pa +
            self.w_acc * s_acc
        )
        df["priority_score"] = np.round(priority_score, 3)

        # Categorize into Priority Action Tiers
        categories = []
        actions = []

        for score, dist_ha in zip(df["priority_score"], df["recent_disturbance_ha"]):
            if score >= 0.60 or dist_ha >= 2.0:
                categories.append("HIGH_PRIORITY")
                actions.append(
                    "High priority inspection: Schedule prompt field ground-truthing and coordinate patrol planning."
                )
            elif score >= 0.35 or dist_ha > 0.0:
                categories.append("MEDIUM_PRIORITY")
                actions.append(
                    "Moderate priority: Review recent high-resolution optical imagery and schedule secondary drone/beat check."
                )
            else:
                categories.append("ROUTINE_MONITORING")
                actions.append(
                    "Routine surveillance: Continue automated satellite surveillance and monitor seasonal trends."
                )

        df["priority_category"] = categories
        df["recommended_action"] = actions

        df = df.sort_values(by="priority_score", ascending=False).reset_index(drop=True)
        df["rank"] = df.index + 1

        return df

    def export_prioritization_table(
        self,
        prioritized_gdf: gpd.GeoDataFrame,
        output_csv: str = "outputs/tables/prevention_priorities.csv",
        output_geojson: str = "outputs/tables/prevention_priorities.geojson"
    ):
        """Exports prioritized zones to CSV and GeoJSON for dashboard and GIS layers."""
        os.makedirs(os.path.dirname(output_csv), exist_ok=True)
        
        cols_csv = [
            "rank", "zone_id", "centroid_lat", "centroid_lon", "priority_score",
            "priority_category", "predicted_risk_score", "recent_disturbance_ha",
            "protected_area_overlap", "recommended_action"
        ]
        available_cols = [c for c in cols_csv if c in prioritized_gdf.columns]
        prioritized_gdf[available_cols].to_csv(output_csv, index=False)
        prioritized_gdf.to_file(output_geojson, driver="GeoJSON")
        logger.info("Exported %d prioritized prevention zones to %s and %s", len(prioritized_gdf), output_csv, output_geojson)
