"""
ForestGuard AI - Multi-Factor Illegality Screening Engine
Computes an explainable Illegality Suspicion Score (0.00 - 1.00) and
Legality Screening Status for detected forest disturbance polygons by combining:
  1. Protected-Area Legal Status (WCMC/WDPA Core vs Buffer vs Outside)
  2. Land-Cover Forest vs Cropland Exclusion (ESA WorldCover v200)
  3. Natural Wildfire Exclusion (NASA FIRMS thermal hotspots)
  4. Geometric Clearing Signature (Polygon Rectangularity & patch size)
  5. Approved Permits / Clearances Cross-Check (PARIVESH / Concession GeoJSON)

Scientific Integrity Principle:
Satellite screening computes an administrative *Illegality Suspicion Score*,
never a final criminal verdict. Official permit checks & field verification remain mandatory.
"""

import os
import logging
from typing import Dict, Any, Optional, List
import numpy as np
import pandas as pd
import geopandas as gpd

from modules.india_regions import get_recommended_crs_for_bbox

logger = logging.getLogger("ForestGuard.LegalityScreening")


class IllegalityScreeningEngine:
    """
    Evaluates detected candidate disturbance polygons across 5 legal,
    environmental, and geometric parameters to distinguish likely unauthorized
    clearing from agricultural harvesting, wildfire, or permitted activity.
    """

    def __init__(
        self,
        permits_path: str = "data/reference/approved_clearances.geojson",
        w_wdpa: float = 0.35,
        w_forest_cover: float = 0.20,
        w_no_fire: float = 0.15,
        w_shape: float = 0.15,
        w_no_permit: float = 0.15
    ):
        self.permits_path = permits_path
        total = w_wdpa + w_forest_cover + w_no_fire + w_shape + w_no_permit
        self.w_wdpa = w_wdpa / total
        self.w_forest_cover = w_forest_cover / total
        self.w_no_fire = w_no_fire / total
        self.w_shape = w_shape / total
        self.w_no_permit = w_no_permit / total
        self.permits_gdf = self._load_permits()

    def _load_permits(self) -> Optional[gpd.GeoDataFrame]:
        """Loads optional approved forest-clearance / concession permits GeoJSON."""
        if self.permits_path and os.path.exists(self.permits_path):
            try:
                gdf = gpd.read_file(self.permits_path)
                if not gdf.empty:
                    logger.info("Loaded %d approved permit polygons from %s", len(gdf), self.permits_path)
                    return gdf
            except Exception as e:
                logger.warning("Could not load permits file %s: %s", self.permits_path, str(e))
        return None

    @staticmethod
    def compute_rectangularity(geom) -> float:
        """
        Computes geometric rectangularity = Area / MinimumRotatedRectangleArea in (0, 1].
        Sharp rectangular clearings (>0.65) strongly correlate with intentional human clearing.
        """
        if geom is None or geom.is_empty or geom.area <= 0:
            return 0.0
        try:
            mrr = geom.minimum_rotated_rectangle
            if mrr is None or mrr.is_empty or mrr.area <= 0:
                return 0.0
            return float(np.clip(geom.area / mrr.area, 0.0, 1.0))
        except Exception:
            return 0.0

    def evaluate_disturbances(
        self,
        screened_gdf: gpd.GeoDataFrame,
        gee_context: Optional[Dict[str, Any]] = None,
        permits_gdf: Optional[gpd.GeoDataFrame] = None
    ) -> gpd.GeoDataFrame:
        """
        Attaches 5-parameter legality screening fields to each disturbance polygon:
          - rectangularity_score
          - land_cover_class
          - fire_hotspot_detected
          - permit_overlap
          - illegality_suspicion_score (0.00 - 1.00)
          - legality_screening_status
          - legality_rationale
        """
        if screened_gdf is None or screened_gdf.empty:
            return screened_gdf

        df = screened_gdf.copy()
        active_permits = permits_gdf if permits_gdf is not None else self.permits_gdf

        # Project geometries to metric CRS for accurate rectangularity calculation
        if df.crs and df.crs.is_geographic:
            try:
                bounds = list(df.total_bounds)
                metric_crs = df.estimate_utm_crs() or get_recommended_crs_for_bbox(bounds)
                geom_metric = df.to_crs(metric_crs).geometry
            except Exception:
                geom_metric = df.geometry
        else:
            geom_metric = df.geometry

        # Optional permit spatial join
        permit_hits = set()
        if active_permits is not None and not active_permits.empty:
            try:
                p_matched = active_permits.to_crs(df.crs) if df.crs and active_permits.crs != df.crs else active_permits
                p_join = gpd.sjoin(df[["region_id", "geometry"]], p_matched[["geometry"]], how="inner", predicate="intersects")
                permit_hits = set(p_join["region_id"].tolist())
            except Exception as e:
                logger.warning("Permit spatial join failed: %s", str(e))

        # Extract environmental context from GEE (ESA WorldCover + NASA FIRMS) if available
        ctx = gee_context or {}
        has_live_ctx = bool(ctx)
        tree_pct = float(ctx.get("tree_cover_pct", 75.0))
        crop_pct = float(ctx.get("cropland_pct", 10.0))
        has_fire = bool(ctx.get("has_active_fire", False))
        fire_count = int(ctx.get("firms_fire_hotspots", 0))
        dominant_lc = ctx.get("dominant_land_cover", "Forest Canopy (Unverified Online)" if not has_live_ctx else "Tree Cover / Forest")

        # Forest-type score from ESA WorldCover
        if has_live_ctx:
            if crop_pct >= 50.0 and tree_pct < 30.0:
                s_forest = 0.05  # Mostly cropland/agriculture
            elif tree_pct >= 40.0:
                s_forest = 1.0
            else:
                s_forest = min(max(tree_pct / 50.0, 0.2), 0.9)
        else:
            s_forest = 0.75  # Neutral forest assumption when offline

        # No-fire score from NASA FIRMS
        if has_live_ctx:
            s_no_fire = 0.30 if has_fire else 1.0
            fire_label = f"Yes ({fire_count} FIRMS hotspots)" if has_fire else "No active fire (Mechanical clearing signal)"
        else:
            s_no_fire = 0.70
            fire_label = "Not queried (Offline mode)"

        rect_scores = []
        lc_labels = []
        fire_labels = []
        permit_flags = []
        suspicion_scores = []
        legality_statuses = []
        rationales = []

        for idx, (row_idx, row) in enumerate(df.iterrows()):
            rid = row.get("region_id", f"REG-{idx+1}")
            pa_text = str(row.get("protected_area_intersection", "")).lower()
            area_ha = float(row.get("area_ha", 1.0) or 1.0)

            # 1. WDPA Protected-Area score
            if "core" in pa_text:
                s_wdpa = 1.0
                pa_desc = "Inside Core Sanctuary"
            elif "buffer" in pa_text or "within" in pa_text:
                s_wdpa = 0.60
                pa_desc = "Inside Buffer / Protected Perimeter"
            else:
                s_wdpa = 0.20
                pa_desc = "Outside Mapped Sanctuary"

            # 4. Geometric clearing signature (Rectangularity + size)
            rect = self.compute_rectangularity(geom_metric.iloc[idx])
            size_factor = 1.0 if area_ha >= 0.5 else 0.6
            s_shape = float(np.clip(0.75 * rect + 0.25 * size_factor, 0.0, 1.0))

            # 5. Permit overlap check
            has_permit = rid in permit_hits
            s_no_permit = 0.0 if has_permit else 1.0

            # Composite Illegality Suspicion Score [0.00 - 1.00]
            raw_score = (
                self.w_wdpa * s_wdpa +
                self.w_forest_cover * s_forest +
                self.w_no_fire * s_no_fire +
                self.w_shape * s_shape +
                self.w_no_permit * s_no_permit
            )
            score = round(float(np.clip(raw_score, 0.0, 1.0)), 3)

            # Classification tiers
            if has_permit:
                status = "PERMITTED_ACTIVITY"
                score = round(min(score, 0.25), 3)
                rationale = f"Overlaps approved clearance permit boundary ({pa_desc})."
            elif has_live_ctx and crop_pct >= 50.0 and tree_pct < 30.0:
                status = "LIKELY_NATURAL_OR_AGRICULTURAL"
                rationale = f"ESA WorldCover indicates {crop_pct:.0f}% cropland (likely harvest cycle, not deforestation)."
            elif score >= 0.70:
                status = "HIGH_ILLEGALITY_SUSPICION"
                rationale = (
                    f"{pa_desc}; {dominant_lc}; {fire_label}; "
                    f"geometric rectangularity {rect:.2f}; no permit on file."
                )
            elif score >= 0.40:
                status = "MODERATE_SUSPICION_PERMIT_CHECK"
                rationale = (
                    f"{pa_desc}; {dominant_lc}; {fire_label}; "
                    f"verify PARIVESH / revenue clearance permits."
                )
            else:
                status = "LIKELY_NATURAL_OR_AGRICULTURAL"
                rationale = f"Low suspicion ({pa_desc}; {fire_label}; irregular/natural boundary {rect:.2f})."

            rect_scores.append(round(rect, 3))
            lc_labels.append(dominant_lc)
            fire_labels.append(fire_label)
            permit_flags.append(has_permit)
            suspicion_scores.append(score)
            legality_statuses.append(status)
            rationales.append(rationale)

        df["rectangularity_score"] = rect_scores
        df["land_cover_class"] = lc_labels
        df["fire_hotspot_detected"] = fire_labels
        df["permit_overlap"] = permit_flags
        df["illegality_suspicion_score"] = suspicion_scores
        df["legality_screening_status"] = legality_statuses
        df["legality_rationale"] = rationales
        return df

    @staticmethod
    def summarize_legality(screened_gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """Aggregates legality screening counts and max/mean suspicion scores."""
        if screened_gdf is None or screened_gdf.empty or "illegality_suspicion_score" not in screened_gdf.columns:
            return {
                "high_suspicion_count": 0,
                "moderate_suspicion_count": 0,
                "natural_or_agri_count": 0,
                "permitted_count": 0,
                "max_suspicion_score": 0.0,
                "mean_suspicion_score": 0.0,
                "top_status": "NO_DISTURBANCE"
            }

        statuses = screened_gdf["legality_screening_status"]
        scores = screened_gdf["illegality_suspicion_score"]
        high_c = int((statuses == "HIGH_ILLEGALITY_SUSPICION").sum())
        mod_c = int((statuses == "MODERATE_SUSPICION_PERMIT_CHECK").sum())
        nat_c = int((statuses == "LIKELY_NATURAL_OR_AGRICULTURAL").sum())
        perm_c = int((statuses == "PERMITTED_ACTIVITY").sum())

        if high_c > 0:
            top_status = "HIGH_ILLEGALITY_SUSPICION"
        elif mod_c > 0:
            top_status = "MODERATE_SUSPICION_PERMIT_CHECK"
        elif nat_c > 0:
            top_status = "LIKELY_NATURAL_OR_AGRICULTURAL"
        else:
            top_status = "PERMITTED_ACTIVITY"

        return {
            "high_suspicion_count": high_c,
            "moderate_suspicion_count": mod_c,
            "natural_or_agri_count": nat_c,
            "permitted_count": perm_c,
            "max_suspicion_score": round(float(scores.max()), 3),
            "mean_suspicion_score": round(float(scores.mean()), 3),
            "top_status": top_status
        }
