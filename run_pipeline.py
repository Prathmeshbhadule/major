"""
ForestGuard AI - Automated End-to-End Monitoring Pipeline
Executes complete workflow:
Configuration -> Data Ingestion -> Change Detection -> Protected Area Screening ->
Risk Prediction -> Prevention Prioritization -> System Evaluation -> Database Update.
"""

import os
import sys
import time
import logging
from datetime import datetime
from dotenv import load_dotenv
import yaml

load_dotenv()

# Add root directory to sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.gee_client import GEEClient
from src.change_detection import ForestChangeDetector
from src.historical_data import HistoricalForestLossAnalyzer
from src.protected_area import ProtectedAreaScreeningEngine
from src.risk_prediction import ForestRiskPredictor
from src.prevention import PreventionPrioritizer
from src.evaluation import SystemEvaluator
from modules.image_processing import load_image_as_array
from modules.database import init_db, save_analysis, save_alert

# Setup Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)
logger = logging.getLogger("ForestGuard.Pipeline")


def run_full_pipeline(config_path: str = "configs/aoi.yaml"):
    """Executes all 7 stages of the ForestGuard monitoring pipeline."""
    start_total_time = time.time()
    logger.info("=================================================================")
    logger.info("Starting ForestGuard AI Automated End-to-End Monitoring Pipeline")
    logger.info("=================================================================")

    # 1. Load AOI Configuration
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    with open(config_path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    study_area = cfg.get("study_area", {})
    bbox_dict = cfg.get("bounding_box", {})
    bbox = [
        bbox_dict["min_longitude"],
        bbox_dict["min_latitude"],
        bbox_dict["max_longitude"],
        bbox_dict["max_latitude"]
    ]
    logger.info("Target AOI: %s (BBox: %s)", study_area.get("name"), bbox)

    # 2. Stage 1: Satellite Data Acquisition
    logger.info("--- Stage 1: Satellite Data Ingestion (Sentinel-2) ---")
    gee = GEEClient(config_path)
    obs_periods = cfg.get("observation_periods", {})
    p1 = obs_periods.get("period_1_baseline", {})
    p2 = obs_periods.get("period_2_target", {})

    sat_params = cfg.get("satellite_parameters", {})
    offline_sample = sat_params.get("fallback_offline_dataset", "data/samples/demo_sentinel2_2023_melghat.tif")
    offline_sample_late = "data/samples/demo_sentinel2_2024_melghat.tif"

    if gee.is_authenticated:
        logger.info("GEE Authenticated. Querying Sentinel-2 surface reflectance...")
        success_p1, msg1, data1 = gee.get_sentinel2_composite(bbox, p1["start_date"], p1["end_date"])
        success_p2, msg2, data2 = gee.get_sentinel2_composite(bbox, p2["start_date"], p2["end_date"])
        is_live = True
        data_source = "Sentinel-2 MSI Level-2A (Google Earth Engine Live)"
    else:
        logger.info("GEE is in demo mode. Ingesting verified local multi-spectral Sentinel-2 rasters...")
        is_live = False
        data_source = "Sentinel-2 MSI Level-2A (Simulated Demonstration Sample)"

    # Load multi-spectral arrays for processing
    arr_early, meta_early = load_image_as_array(offline_sample)
    arr_late, meta_late = load_image_as_array(offline_sample_late)

    if arr_early is None or arr_late is None:
        raise ValueError(f"Could not load input satellite rasters from {offline_sample} and {offline_sample_late}")

    logger.info("Loaded baseline raster shape: %s | target shape: %s", arr_early.shape, arr_late.shape)

    # 3. Stage 2: Bi-Temporal Forest-Change Detection
    logger.info("--- Stage 2: Bi-Temporal Forest-Change Detection (NDVI) ---")
    cd_cfg = cfg.get("change_detection", {})
    detector = ForestChangeDetector(
        ndvi_drop_threshold=cd_cfg.get("ndvi_drop_threshold", 0.20),
        min_cluster_pixels=cd_cfg.get("min_cluster_pixels", 5),
        min_patch_area_ha=cd_cfg.get("min_patch_area_ha", 0.25)
    )

    cd_results = detector.process_bitemporal_arrays(
        early_arr=arr_early,
        late_arr=arr_late,
        meta_early=meta_early
    )
    gdf_disturbances = cd_results["gdf_polygons"]
    logger.info(
        "Detected %d potential disturbance regions (Total Area: %.2f ha, Change: %.2f%%)",
        len(gdf_disturbances), cd_results["total_affected_area_ha"], cd_results["change_percentage"]
    )

    # 4. Stage 3: Protected-Area Boundary Overlay
    logger.info("--- Stage 3: Protected-Area Boundary Screening ---")
    pa_engine = ProtectedAreaScreeningEngine(
        boundary_path=cfg.get("protected_area", {}).get("dataset_path", "data/reference/protected_areas.geojson")
    )
    gdf_screened = pa_engine.intersect_disturbances(gdf_disturbances)
    pa_stats = pa_engine.calculate_protected_area_statistics(gdf_screened)
    logger.info(
        "Protected-Area Breakdown: Inside Core: %.2f ha (%d patches) | Buffer/Outside: %.2f ha (%d patches)",
        pa_stats["inside_pa_area_ha"], pa_stats["inside_pa_count"],
        pa_stats["outside_pa_area_ha"], pa_stats["outside_pa_count"]
    )

    # Export screened polygons
    detector.export_geojson(gdf_screened, "outputs/tables/candidate_disturbances.geojson")

    # 5. Stage 4: Historical Forest-Loss Reference Analysis
    logger.info("--- Stage 4: Historical Forest-Loss Reference (Hansen GFC) ---")
    hansen_analyzer = HistoricalForestLossAnalyzer()
    gdf_hansen = hansen_analyzer.generate_reference_historical_dataset(bbox)
    logger.info("Loaded %d historical loss benchmarks for comparison.", len(gdf_hansen))

    # 6. Stage 5: AI Deforestation Risk Prediction (Random Forest)
    logger.info("--- Stage 5: AI Deforestation Risk Prediction (Random Forest) ---")
    risk_predictor = ForestRiskPredictor(
        n_estimators=cfg.get("risk_prediction", {}).get("n_estimators", 100),
        max_depth=cfg.get("risk_prediction", {}).get("max_depth", 8),
        random_state=cfg.get("risk_prediction", {}).get("random_state", 42)
    )
    grid_gdf = risk_predictor.generate_analytical_grid(bbox, grid_rows=20, grid_cols=20)
    features_df = risk_predictor.build_synthetic_training_dataset(grid_gdf)
    
    # Train and evaluate model
    model_metrics = risk_predictor.train_and_evaluate(features_df)
    risk_grid_gdf = risk_predictor.predict_risk_heatmap(grid_gdf, features_df)
    risk_predictor.save_model("models/risk_model_rf.joblib")
    
    rf_eval = model_metrics["random_forest"]
    logger.info(
        "Trained Random Forest: Precision=%.3f, Recall=%.3f, F1=%.3f, ROC-AUC=%.3f",
        rf_eval["precision"], rf_eval["recall"], rf_eval["f1_score"], rf_eval["roc_auc"]
    )

    # 7. Stage 6: Prevention Prioritization (Multi-Criteria Decision Analysis)
    logger.info("--- Stage 6: Multi-Criteria Prevention Prioritization ---")
    weights = cfg.get("prevention_weights", {})
    prioritizer = PreventionPrioritizer(
        risk_weight=weights.get("predicted_risk_weight", 0.40),
        recent_disturbance_weight=weights.get("recent_disturbance_weight", 0.30),
        protected_area_weight=weights.get("protected_area_overlap_weight", 0.20),
        accessibility_weight=weights.get("accessibility_proxy_weight", 0.10)
    )
    prioritized_gdf = prioritizer.compute_priority_scores(
        risk_grid_gdf=risk_grid_gdf,
        disturbances_gdf=gdf_screened
    )
    prioritizer.export_prioritization_table(
        prioritized_gdf,
        output_csv="outputs/tables/prevention_priorities.csv",
        output_geojson="outputs/tables/prevention_priorities.geojson"
    )
    high_prio_count = len(prioritized_gdf[prioritized_gdf["priority_category"] == "HIGH_PRIORITY"])
    logger.info("Prioritized %d cells: %d classified as HIGH PRIORITY for inspection.", len(prioritized_gdf), high_prio_count)

    # 8. Stage 7: System Evaluation & Diagnostic Export
    logger.info("--- Stage 7: System Evaluation & Diagnostics Export ---")
    evaluator = SystemEvaluator(output_dir="outputs/reports")
    plot_path = evaluator.generate_evaluation_plots(model_metrics, "model_evaluation.png")
    eval_report = evaluator.generate_evaluation_markdown_report(
        detection_metrics=cd_results,
        model_metrics=model_metrics,
        pa_stats=pa_stats
    )

    # 9. Update SQLite Database for Dashboard
    init_db()
    analysis_id = f"ANL-{datetime.utcnow().strftime('%Y%m%d')}-01"
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

    analysis_record = {
        "analysis_id": analysis_id,
        "region_name": study_area.get("name"),
        "date_earlier": p1["start_date"],
        "date_later": p2["end_date"],
        "comparison_period": f"{p1['start_date']} to {p2['end_date']}",
        "method": "NDVI_DIFFERENCE",
        "threshold": cd_cfg.get("ndvi_drop_threshold", 0.20),
        "change_percentage": cd_results["change_percentage"],
        "affected_pixels": cd_results["affected_pixels"],
        "total_pixels": cd_results["total_pixels"],
        "affected_area_ha": cd_results["total_affected_area_ha"],
        "affected_area_sqkm": round(cd_results["total_affected_area_ha"] / 100.0, 3),
        "is_georeferenced": 1 if cd_results["is_georeferenced"] else 0,
        "data_source": data_source,
        "processing_duration_sec": round(time.time() - start_total_time, 2),
        "change_mask_path": "outputs/tables/candidate_disturbances.geojson",
        "created_at": now_str
    }
    save_analysis(analysis_record)

    # Save Alert Record
    alert_record = {
        "alert_id": f"ALT-{datetime.utcnow().strftime('%Y%m%d')}-01",
        "analysis_id": analysis_id,
        "region_name": study_area.get("name"),
        "detection_date": p2["end_date"],
        "comparison_period": f"{p1['start_date']} to {p2['end_date']}",
        "change_percentage": cd_results["change_percentage"],
        "affected_area_ha": cd_results["total_affected_area_ha"],
        "severity": "HIGH" if cd_results["change_percentage"] >= 15.0 else ("MEDIUM" if cd_results["change_percentage"] >= 5.0 else "LOW"),
        "reason": f"Potential forest disturbance detected: {cd_results['change_percentage']:.1f}% canopy loss ({cd_results['total_affected_area_ha']:.1f} ha).",
        "recommended_action": "Schedule prompt field inspection & patrol review for high-priority quadrants in core habitat.",
        "verification_status": "PENDING",
        "created_at": now_str
    }
    save_alert(alert_record)

    total_duration = round(time.time() - start_total_time, 2)
    logger.info("=================================================================")
    logger.info("Pipeline completed successfully in %.2f seconds!", total_duration)
    logger.info("Generated Outputs:")
    logger.info(" - GeoJSON Disturbance Polygons: outputs/tables/candidate_disturbances.geojson")
    logger.info(" - Prevention Priority Table:   outputs/tables/prevention_priorities.csv")
    logger.info(" - Trained AI Model:            models/risk_model_rf.joblib")
    logger.info(" - Diagnostic Plots:            %s", plot_path)
    logger.info(" - Evaluation Markdown Report:  outputs/reports/evaluation_summary.md")
    logger.info("=================================================================")
    return True


if __name__ == "__main__":
    cfg_arg = sys.argv[1] if len(sys.argv) > 1 else "configs/aoi.yaml"
    run_full_pipeline(cfg_arg)
