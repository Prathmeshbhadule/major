"""
ForestWatch AI - Demonstration Data Seeder & Workflow
Populates the system with realistic offline demonstration data,
analyses, and alerts clearly labeled as simulated.
"""

import os
import json
import logging
from typing import Dict, Any, List
from PIL import Image
import numpy as np

from modules.database import init_db, save_analysis, save_alert
from modules.image_processing import load_image_as_array
from modules.change_detection import detect_rgb_difference, detect_ndvi_change
from modules.area_calculation import calculate_affected_area
from modules.alert_generation import evaluate_and_generate_alert

logger = logging.getLogger("ForestWatch.DemoLoader")


def seed_demo_database(db_path: str = "forestwatch.db") -> bool:
    """Seeds the SQLite database with demonstration records."""
    init_db(db_path)

    # Demo Analysis 1: Georeferenced Melghat Tiger Reserve (High Severity Clearing)
    analysis_1 = {
        "analysis_id": "ANL-MELGHAT-2024",
        "region_name": "Melghat Tiger Reserve, Maharashtra",
        "date_earlier": "2023-03-15",
        "date_later": "2024-03-20",
        "comparison_period": "2023-03-15 to 2024-03-20",
        "method": "NDVI_CHANGE",
        "threshold": 0.20,
        "change_percentage": 11.45,
        "affected_pixels": 30018,
        "total_pixels": 262144,
        "affected_area_ha": 300.18,
        "affected_area_sqkm": 3.002,
        "is_georeferenced": 1,
        "data_source": "Sentinel-2 (Simulated Demonstration)",
        "processing_duration_sec": 0.42,
        "change_mask_path": "data/samples/demo_ground_truth_mask.png",
        "created_at": "2024-03-21 10:15:00 UTC"
    }
    save_analysis(analysis_1, db_path)

    alert_1 = {
        "alert_id": "ALT-MELGHAT-01",
        "analysis_id": "ANL-MELGHAT-2024",
        "region_name": "Melghat Tiger Reserve, Maharashtra",
        "detection_date": "2024-03-20",
        "comparison_period": "2023-03-15 to 2024-03-20",
        "change_percentage": 11.45,
        "affected_area_ha": 300.18,
        "severity": "MEDIUM",
        "reason": "Potential forest-cover loss detected. Moderate surface alteration detected (11.5% canopy loss).",
        "recommended_action": "Schedule secondary review and dispatch local forest beat officer for field verification.",
        "verification_status": "UNDER_REVIEW",
        "created_at": "2024-03-21 10:15:02 UTC"
    }
    save_alert(alert_1, db_path)

    # Demo Analysis 2: Tadoba Reserve Western Boundary (High Severity)
    analysis_2 = {
        "analysis_id": "ANL-TADOBA-2024",
        "region_name": "Tadoba Andhari Reserve, Maharashtra",
        "date_earlier": "2023-11-01",
        "date_later": "2024-04-10",
        "comparison_period": "2023-11-01 to 2024-04-10",
        "method": "RGB_DIFFERENCE",
        "threshold": 35.0,
        "change_percentage": 22.80,
        "affected_pixels": 59768,
        "total_pixels": 262144,
        "affected_area_ha": None,  # Non-georeferenced
        "affected_area_sqkm": None,
        "is_georeferenced": 0,
        "data_source": "Aerial Survey (Simulated RGB)",
        "processing_duration_sec": 0.38,
        "change_mask_path": None,
        "created_at": "2024-04-11 14:30:00 UTC"
    }
    save_analysis(analysis_2, db_path)

    alert_2 = {
        "alert_id": "ALT-TADOBA-02",
        "analysis_id": "ANL-TADOBA-2024",
        "region_name": "Tadoba Andhari Reserve, Maharashtra",
        "detection_date": "2024-04-10",
        "comparison_period": "2023-11-01 to 2024-04-10",
        "change_percentage": 22.80,
        "affected_area_ha": None,
        "severity": "HIGH",
        "reason": "Potential forest-cover loss detected. High canopy disturbance detected (22.8% change).",
        "recommended_action": "Prompt ground-truth inspection and ranger patrol dispatch recommended. Inspect recent perimeter encroachments.",
        "verification_status": "PENDING",
        "created_at": "2024-04-11 14:30:05 UTC"
    }
    save_alert(alert_2, db_path)

    # Demo Analysis 3: Koyna Sanctuary Northern Buffer (Low Severity)
    analysis_3 = {
        "analysis_id": "ANL-KOYNA-2024",
        "region_name": "Koyna Wildlife Sanctuary, Maharashtra",
        "date_earlier": "2024-01-10",
        "date_later": "2024-05-15",
        "comparison_period": "2024-01-10 to 2024-05-15",
        "method": "RGB_DIFFERENCE",
        "threshold": 30.0,
        "change_percentage": 4.12,
        "affected_pixels": 10800,
        "total_pixels": 262144,
        "affected_area_ha": None,
        "affected_area_sqkm": None,
        "is_georeferenced": 0,
        "data_source": "RapidEye (Simulated RGB)",
        "processing_duration_sec": 0.35,
        "change_mask_path": None,
        "created_at": "2024-05-16 09:00:00 UTC"
    }
    save_analysis(analysis_3, db_path)

    alert_3 = {
        "alert_id": "ALT-KOYNA-03",
        "analysis_id": "ANL-KOYNA-2024",
        "region_name": "Koyna Wildlife Sanctuary, Maharashtra",
        "detection_date": "2024-05-15",
        "comparison_period": "2024-01-10 to 2024-05-15",
        "change_percentage": 4.12,
        "affected_area_ha": None,
        "severity": "LOW",
        "reason": "Potential forest-cover loss detected. Minor surface variation detected (4.1% change).",
        "recommended_action": "Log event for periodic observation. Verify whether change is attributable to seasonal deciduous leaf fall.",
        "verification_status": "VERIFIED_LEGAL",
        "created_at": "2024-05-16 09:00:02 UTC"
    }
    save_alert(alert_3, db_path)

    logger.info("Demo database seeded successfully with 3 analyses and 3 alerts.")
    return True


def run_demo_pipeline(dataset_key: str = "melghat_geotiff_demo") -> Dict[str, Any]:
    """
    Executes the change detection and area calculation pipeline on the selected demo dataset.
    Returns full results ready for session state display.
    """
    samples_dir = "data/samples"
    datasets_file = os.path.join(samples_dir, "datasets.json")
    
    if not os.path.exists(datasets_file):
        raise FileNotFoundError("Demo datasets catalog not found.")

    with open(datasets_file, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    selected = next((d for d in catalog.get("datasets", []) if d["id"] == dataset_key), None)
    if not selected:
        selected = catalog["datasets"][0]

    early_path = os.path.join(samples_dir, selected["earlier_file"])
    late_path = os.path.join(samples_dir, selected["later_file"])

    img_early, meta_early = load_image_as_array(early_path)
    img_late, meta_late = load_image_as_array(late_path)

    if img_early is None or img_late is None:
        raise ValueError(f"Could not load sample images from {early_path} and {late_path}")

    # If 4-band multispectral, use NDVI change detection; otherwise RGB Difference
    if img_early.ndim >= 3 and img_early.shape[2] >= 4 and img_late.ndim >= 3 and img_late.shape[2] >= 4:
        detection_res = detect_ndvi_change(img_early, img_late, ndvi_drop_threshold=0.20)
    else:
        detection_res = detect_rgb_difference(img_early, img_late, threshold=30.0)

    # Compute area metrics
    area_res = calculate_affected_area(
        metadata=meta_early,
        total_pixels=detection_res["total_pixels"],
        affected_pixels=detection_res["affected_pixels"]
    )

    # Generate alert
    alert = evaluate_and_generate_alert(
        analysis_id=f"ANL-DEMO-{dataset_key.upper()[:8]}",
        region_name=selected["region"],
        detection_date=selected["date_later"],
        comparison_period=f"{selected['date_earlier']} to {selected['date_later']}",
        change_percentage=detection_res["change_percentage"],
        affected_area_ha=area_res["affected_area_ha"],
        method=detection_res["method"],
        auto_persist=True
    )

    return {
        "dataset_info": selected,
        "meta_early": meta_early,
        "meta_late": meta_late,
        "detection_results": detection_res,
        "area_results": area_res,
        "alert": alert
    }
