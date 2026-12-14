"""
Test Suite: Pan-India Coverage, Dynamic CRS Selection & Non-Maharashtra AOIs
Verifies that UTM zones, scale estimation, protected-area overlays,
and prevention prioritization work across any region in India.
"""

import numpy as np
import geopandas as gpd
from shapely.geometry import box

from modules.india_regions import (
    INDIA_FOREST_REGIONS,
    get_utm_epsg_for_point,
    get_recommended_crs_for_bbox,
    recommend_scale_for_bbox
)
from src.change_detection import ForestChangeDetector
from src.protected_area import ProtectedAreaScreeningEngine
from src.risk_prediction import ForestRiskPredictor
from src.prevention import PreventionPrioritizer


def test_dynamic_utm_zones_across_india():
    """Tests accurate UTM EPSG zone selection from Gujarat (42N) to Arunachal (47N)."""
    assert get_utm_epsg_for_point(70.79, 21.13) == "EPSG:32642"   # Gir, Gujarat
    assert get_utm_epsg_for_point(77.20, 21.45) == "EPSG:32643"   # Melghat, Maharashtra
    assert get_utm_epsg_for_point(80.61, 22.33) == "EPSG:32644"   # Kanha, MP
    assert get_utm_epsg_for_point(86.35, 21.88) == "EPSG:32645"   # Similipal, Odisha
    assert get_utm_epsg_for_point(93.36, 26.62) == "EPSG:32646"   # Kaziranga, Assam
    assert get_utm_epsg_for_point(96.38, 27.49) == "EPSG:32647"   # Namdapha, Arunachal

    # Pan-India multi-zone span (> 6 degrees longitude) should pick India LCC
    assert get_recommended_crs_for_bbox([68.0, 6.5, 97.5, 37.5]) == "EPSG:7755"


def test_recommend_scale_for_large_regions():
    """Tests that spatial scale scales safely for larger Indian regions."""
    small_scale = recommend_scale_for_bbox([77.15, 21.40, 77.25, 21.50])
    state_scale = recommend_scale_for_bbox([72.65, 15.60, 80.90, 22.03])
    assert small_scale <= 20
    assert state_scale >= 500


def test_change_detection_dynamic_area_assam():
    """Tests NDVI polygonization & dynamic UTM 46N metric area calculation in Assam."""
    # Kaziranga, Assam (~93.3E, 26.6N)
    early = np.zeros((40, 40, 4), dtype=np.float32)
    early[:, :, 0] = 30.0
    early[:, :, 3] = 220.0
    late = early.copy()
    late[5:25, 5:25, 0] = 160.0
    late[5:25, 5:25, 3] = 40.0

    # 0.0001 deg ~ 10m
    meta = {
        "is_geotiff": True,
        "crs": "EPSG:4326",
        "transform": [0.0001, 0.0, 93.30, 0.0, -0.0001, 26.65]
    }
    detector = ForestChangeDetector(ndvi_drop_threshold=0.20, min_cluster_pixels=3, min_patch_area_ha=0.1)
    res = detector.process_bitemporal_arrays(early, late, meta)
    assert res["success"] is True
    assert res["candidate_regions_count"] >= 1
    assert res["total_affected_area_ha"] > 0.0


def test_protected_area_and_prevention_wayanad_kerala(tmp_path):
    """Tests spatial protected-area overlay & MCDA prioritization in Kerala (non-Maharashtra)."""
    wayanad_bbox = INDIA_FOREST_REGIONS["Wayanad - Nilgiri Biosphere, Kerala/Tamil Nadu"]["bbox"]
    pa_path = str(tmp_path / "wayanad_pa.geojson")

    pa_engine = ProtectedAreaScreeningEngine(
        boundary_path=pa_path,
        bbox=wayanad_bbox,
        region_name="Wayanad Biosphere"
    )
    assert pa_engine.protected_gdf is not None
    assert len(pa_engine.protected_gdf) == 2

    # Predictor & grid on Wayanad
    predictor = ForestRiskPredictor(n_estimators=10, max_depth=3, random_state=42)
    grid_gdf = predictor.generate_analytical_grid(wayanad_bbox, grid_rows=8, grid_cols=8)
    features_df = predictor.build_synthetic_training_dataset(grid_gdf, seed=42)
    predictor.train_and_evaluate(features_df)
    risk_gdf = predictor.predict_risk_heatmap(grid_gdf, features_df)

    prioritizer = PreventionPrioritizer()
    prio_gdf = prioritizer.compute_priority_scores(risk_gdf, protected_gdf=pa_engine.protected_gdf)

    # Confirm spatial join properly identified Core Critical Habitat in Kerala (not stuck on Melghat!)
    assert (prio_gdf["protected_area_overlap"] == "Core Critical Habitat").any()
    assert (prio_gdf["protected_area_overlap"] == "Regulated Buffer Zone").any()
