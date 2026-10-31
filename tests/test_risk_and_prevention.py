"""
Test Suite: Protected-Area Screening, AI Risk Prediction & Prevention Prioritization
Verifies spatial overlay, Random Forest training/evaluation, and MCDA ranking.
"""

import pytest
import geopandas as gpd
from shapely.geometry import box

from src.protected_area import ProtectedAreaScreeningEngine
from src.risk_prediction import ForestRiskPredictor
from src.prevention import PreventionPrioritizer


def test_protected_area_screening(tmp_path):
    """Tests spatial intersection and classification of disturbances against protected areas."""
    pa_path = str(tmp_path / "test_pa.geojson")
    pa_engine = ProtectedAreaScreeningEngine(boundary_path=pa_path)

    # Candidate disturbance polygon inside core habitat
    p_inside = box(77.180, 21.430, 77.190, 21.440)
    # Candidate disturbance outside
    p_outside = box(77.050, 21.300, 77.060, 21.310)

    dist_gdf = gpd.GeoDataFrame([
        {"region_id": "REG-001", "area_ha": 5.0, "geometry": p_inside},
        {"region_id": "REG-002", "area_ha": 3.0, "geometry": p_outside}
    ], crs="EPSG:4326")

    screened = pa_engine.intersect_disturbances(dist_gdf)
    assert len(screened) == 2
    assert "protected_area_intersection" in screened.columns

    # First polygon should overlap mapped protected area
    row1 = screened[screened["region_id"] == "REG-001"].iloc[0]
    assert "within" in row1["protected_area_intersection"].lower()

    # Second polygon should be outside
    row2 = screened[screened["region_id"] == "REG-002"].iloc[0]
    assert "outside" in row2["protected_area_intersection"].lower()


def test_risk_predictor_training_and_prediction(tmp_path):
    """Tests Random Forest risk model training, evaluation, and heatmap prediction."""
    predictor = ForestRiskPredictor(n_estimators=20, max_depth=4, random_state=42)
    bbox = [77.15, 21.40, 77.25, 21.50]
    
    grid_gdf = predictor.generate_analytical_grid(bbox, grid_rows=8, grid_cols=8)
    assert len(grid_gdf) == 64

    features_df = predictor.build_synthetic_training_dataset(grid_gdf, seed=42)
    assert len(features_df) == 64
    assert "future_loss_target_t_plus_1" in features_df.columns

    metrics = predictor.train_and_evaluate(features_df)
    assert predictor.is_trained is True
    assert "random_forest" in metrics
    assert "roc_auc" in metrics["random_forest"]

    # Predict risk scores
    risk_gdf = predictor.predict_risk_heatmap(grid_gdf, features_df)
    assert "predicted_risk_score" in risk_gdf.columns
    assert (risk_gdf["predicted_risk_score"] >= 0.0).all()
    assert (risk_gdf["predicted_risk_score"] <= 1.0).all()


def test_prevention_prioritizer_mcda():
    """Tests multi-criteria priority scoring and ranking."""
    predictor = ForestRiskPredictor(n_estimators=10, max_depth=3, random_state=42)
    bbox = [77.15, 21.40, 77.25, 21.50]
    grid_gdf = predictor.generate_analytical_grid(bbox, grid_rows=10, grid_cols=10)
    features_df = predictor.build_synthetic_training_dataset(grid_gdf, seed=42)
    predictor.train_and_evaluate(features_df)
    risk_gdf = predictor.predict_risk_heatmap(grid_gdf, features_df)

    prioritizer = PreventionPrioritizer()
    prio_gdf = prioritizer.compute_priority_scores(risk_gdf)

    assert "priority_score" in prio_gdf.columns
    assert "priority_category" in prio_gdf.columns
    assert "recommended_action" in prio_gdf.columns
    assert "rank" in prio_gdf.columns

    # Ranked descending
    assert prio_gdf["priority_score"].iloc[0] >= prio_gdf["priority_score"].iloc[-1]
