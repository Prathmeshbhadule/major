"""
ForestGuard AI - Prevention Prioritization Engine
Module 6: Multi-Criteria Decision Analysis (MCDA), Normalized Weighted Scoring,
Ranked Inspection Table, and Actionable Field Protocol Recommendations.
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
        # Normalize weights to sum exactly to 1.0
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
        """
        df = risk_grid_gdf.copy()
        n = len(df)

        # 1. Component 1: Predicted Risk Score (already [0, 1])
        s_risk = df["predicted_risk_score"].values if "predicted_risk_score" in df.columns else np.zeros(n)

        # 2. Component 2: Recent Candidate Disturbance Overlap
        recent_dist_ha = np.zeros(n)
        if disturbances_gdf is not None and not disturbances_gdf.empty:
            try:
                # Spatial join: check which candidate disturbances intersect each zone
                joined = gpd.sjoin(df[["zone_id", "geometry"]], disturbances_gdf[["area_ha", "geometry"]], how="inner", predicate="intersects")
                grouped = joined.groupby("zone_id")["area_ha"].sum()
                for zid, ha in grouped.items():
                    idx = df[df["zone_id"] == zid].index
                    recent_dist_ha[idx] = ha
            except Exception as e:
                logger.warning("Disturbance overlay failed: %s", str(e))

        df["recent_disturbance_ha"] = np.round(recent_dist_ha, 2)
        # Normalize disturbance score to [0, 1] using min-max scaling with cap
        max_dist = max(np.max(recent_dist_ha), 5.0)
        s_dist = np.clip(recent_dist_ha / max_dist, 0.0, 1.0)

        # 3. Component 3: Protected Area Ecological Weight
        # 1.0 for Core Tiger Reserve, 0.5 for Buffer, 0.1 for outside
        s_pa = np.ones(n) * 0.1
        pa_status = []
        for _, row in df.iterrows():
            c_lon = row["centroid_lon"]
            c_lat = row["centroid_lat"]
            # Melghat core sanctuary proxy: lon in [77.165, 77.240], lat in [21.415, 21.485]
            if (77.165 <= c_lon <= 77.240) and (21.415 <= c_lat <= 21.485):
                pa_status.append("Core Critical Tiger Habitat")
                s_pa[len(pa_status)-1] = 1.0
            elif (77.150 <= c_lon <= 77.250) and (21.400 <= c_lat <= 21.500):
                pa_status.append("Regulated Buffer Zone")
                s_pa[len(pa_status)-1] = 0.5
            else:
                pa_status.append("Outside Designated Sanctuary")
                s_pa[len(pa_status)-1] = 0.1

        df["protected_area_overlap"] = pa_status

        # 4. Component 4: Accessibility Proxy (higher risk of illegal extraction near access points)
        # Inverted distance to road/track proxy
        s_acc = np.clip(1.0 - (df["centroid_lon"] - 77.15) / 0.1, 0.1, 0.9)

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

        # Sort descending by priority score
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
        
        # CSV Export (without heavy geometry)
        cols_csv = [
            "rank", "zone_id", "centroid_lat", "centroid_lon", "priority_score",
            "priority_category", "predicted_risk_score", "recent_disturbance_ha",
            "protected_area_overlap", "recommended_action"
        ]
        available_cols = [c for c in cols_csv if c in prioritized_gdf.columns]
        prioritized_gdf[available_cols].to_csv(output_csv, index=False)
        
        # GeoJSON Export
        prioritized_gdf.to_file(output_geojson, driver="GeoJSON")
        logger.info("Exported %d prioritized prevention zones to %s and %s", len(prioritized_gdf), output_csv, output_geojson)
