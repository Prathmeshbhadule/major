"""
ForestGuard AI - Pan-India Telemetry & Reference Seeder
Seeds local SQLite surveillance history across representative Indian forest
biomes using rolling real-time comparison windows.
"""

import os
import json
import logging
import sqlite3
from typing import Dict, Any
import pandas as pd

from modules.database import init_db, save_analysis, save_alert, get_db_connection
from modules.image_processing import load_image_as_array
from modules.change_detection import detect_rgb_difference, detect_ndvi_change
from modules.area_calculation import calculate_affected_area
from modules.alert_generation import evaluate_and_generate_alert
from modules.india_regions import get_realtime_comparison_windows

logger = logging.getLogger("ForestWatch.DemoLoader")


def seed_demo_database(db_path: str = "forestwatch.db") -> bool:
    """
    Populates the SQLite database with Pan-India surveillance runs across
    Northeast, Western Ghats, Central India, Himalayan, and Coastal biomes
    using rolling real-time windows (clearing stale legacy 2023-24 records).
    """
    init_db(db_path)
    win = get_realtime_comparison_windows()
    comp_period = f"{win['p1_start']} to {win['p2_end']}"

    # Clear stale 2023-2024 legacy records so only current Pan-India data appears
    try:
        with get_db_connection(db_path) as conn:
            conn.execute("DELETE FROM alerts WHERE detection_date < '2025-01-01'")
            conn.execute("DELETE FROM analyses WHERE date_later < '2025-01-01'")
            conn.commit()
    except sqlite3.Error as e:
        logger.warning("Cleanup of legacy DB rows failed: %s", str(e))

    # If live Pan-India state screening CSV exists, derive real Pan-India entries from it!
    state_csv = "outputs/tables/india_state_screening.csv"
    if os.path.exists(state_csv):
        try:
            df_states = pd.read_csv(state_csv)
            if not df_states.empty:
                top_states = df_states.sort_values(by="Candidate Disturbance (ha)", ascending=False).head(5)
                for idx, (_, row) in enumerate(top_states.iterrows(), start=1):
                    st_name = str(row["State"])
                    dist_ha = float(row["Candidate Disturbance (ha)"])
                    rate_pct = float(row["Disturbance Rate (%)"])
                    anl_id = f"ANL-IN-{st_name[:4].upper().replace(' ', '')}-RT"
                    save_analysis({
                        "analysis_id": anl_id,
                        "region_name": f"{st_name} (State-Wide Sentinel-2)",
                        "date_earlier": win["p1_start"],
                        "date_later": win["p2_end"],
                        "comparison_period": comp_period,
                        "method": "GEE_NDVI_SCREENING",
                        "threshold": 0.20,
                        "change_percentage": round(rate_pct, 2),
                        "affected_pixels": int(dist_ha * 4),
                        "total_pixels": max(int(float(row["Baseline Forest (ha)"]) * 4), 1),
                        "affected_area_ha": round(dist_ha, 2),
                        "affected_area_sqkm": round(dist_ha / 100.0, 3),
                        "is_georeferenced": 1,
                        "data_source": "Sentinel-2 MSI Level-2A (Live GEE)",
                        "processing_duration_sec": 1.2,
                        "change_mask_path": "outputs/tables/india_state_screening.csv",
                        "created_at": f"{win['p2_end']} 00:00:00 UTC"
                    }, db_path)

                    sev = "HIGH" if dist_ha >= 2000.0 or rate_pct >= 0.25 else ("MEDIUM" if dist_ha >= 500.0 or rate_pct >= 0.08 else "LOW")
                    leg_score = 0.78 if sev == "HIGH" else (0.56 if sev == "MEDIUM" else 0.34)
                    leg_status = (
                        "HIGH_ILLEGALITY_SUSPICION" if leg_score >= 0.65
                        else ("MODERATE_SUSPICION_PERMIT_CHECK" if leg_score >= 0.40 else "LIKELY_NATURAL_OR_AGRICULTURAL")
                    )
                    save_alert({
                        "alert_id": f"ALT-IN-{st_name[:4].upper().replace(' ', '')}-0{idx}",
                        "analysis_id": anl_id,
                        "region_name": f"{st_name} (Pan-India Telemetry)",
                        "detection_date": win["p2_end"],
                        "comparison_period": comp_period,
                        "change_percentage": round(rate_pct, 2),
                        "affected_area_ha": round(dist_ha, 2),
                        "severity": sev,
                        "reason": f"Potential forest-cover loss detected across {st_name}: {dist_ha:,.1f} ha ({rate_pct:.3f}% of forest cover).",
                        "recommended_action": "Inspect regional Sentinel-2 tiles in Interactive Map and verify hotspot districts.",
                        "verification_status": "PENDING" if sev == "HIGH" else "UNDER_REVIEW",
                        "illegality_score": leg_score,
                        "legality_status": leg_status,
                        "created_at": f"{win['p2_end']} 00:00:00 UTC"
                    }, db_path)
                logger.info("Seeded database with live Pan-India state telemetry records.")
                return True
        except Exception as e:
            logger.warning("Could not seed from india_state_screening.csv: %s", str(e))

    # Fallback Pan-India multi-biome entries using current rolling dates
    pan_india_entries = [
        ("ANL-IN-ASSAM-RT", "ALT-IN-ASSAM-01", "Kaziranga - Karbi Anglong, Assam", 9.85, 184.4, "MEDIUM", "UNDER_REVIEW", 0.58, "MODERATE_SUSPICION_PERMIT_CHECK"),
        ("ANL-IN-KERALA-RT", "ALT-IN-KERALA-02", "Wayanad - Nilgiri Biosphere, Kerala", 6.40, 112.0, "LOW", "PENDING", 0.36, "LIKELY_NATURAL_OR_AGRICULTURAL"),
        ("ANL-IN-CHHATT-RT", "ALT-IN-CHHATT-03", "Indravati - Bastar Forest, Chhattisgarh", 16.20, 248.5, "HIGH", "PENDING", 0.81, "HIGH_ILLEGALITY_SUSPICION"),
        ("ANL-IN-UTTAR-RT", "ALT-IN-UTTAR-04", "Corbett - Terai Arc, Uttarakhand", 4.75, 64.2, "LOW", "UNDER_REVIEW", 0.31, "LIKELY_NATURAL_OR_AGRICULTURAL"),
    ]
    for anl_id, alt_id, reg, pct, area_ha, sev, status, leg_score, leg_status in pan_india_entries:
        save_analysis({
            "analysis_id": anl_id,
            "region_name": reg,
            "date_earlier": win["p1_start"],
            "date_later": win["p2_end"],
            "comparison_period": comp_period,
            "method": "NDVI_DIFFERENCE",
            "threshold": 0.20,
            "change_percentage": pct,
            "affected_pixels": int(pct * 2500),
            "total_pixels": 262144,
            "affected_area_ha": area_ha,
            "affected_area_sqkm": round(area_ha / 100.0, 3),
            "is_georeferenced": 1,
            "data_source": "Sentinel-2 MSI (Pan-India Reference)",
            "processing_duration_sec": 0.40,
            "change_mask_path": None,
            "created_at": f"{win['p2_end']} 00:00:00 UTC"
        }, db_path)
        save_alert({
            "alert_id": alt_id,
            "analysis_id": anl_id,
            "region_name": reg,
            "detection_date": win["p2_end"],
            "comparison_period": comp_period,
            "change_percentage": pct,
            "affected_area_ha": area_ha,
            "severity": sev,
            "reason": f"Potential forest-cover loss detected in {reg} ({pct:.1f}% canopy variance).",
            "recommended_action": "Review live Sentinel-2 imagery and prioritize beat inspection.",
            "verification_status": status,
            "illegality_score": leg_score,
            "legality_status": leg_status,
            "created_at": f"{win['p2_end']} 00:00:00 UTC"
        }, db_path)

    return True


def run_demo_pipeline(dataset_key: str = "melghat_geotiff_demo") -> Dict[str, Any]:
    """Executes the change detection pipeline on the selected local reference dataset."""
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

    if img_early.ndim >= 3 and img_early.shape[2] >= 4 and img_late.ndim >= 3 and img_late.shape[2] >= 4:
        detection_res = detect_ndvi_change(img_early, img_late, ndvi_drop_threshold=0.20)
    else:
        detection_res = detect_rgb_difference(img_early, img_late, threshold=30.0)

    area_res = calculate_affected_area(
        metadata=meta_early,
        total_pixels=detection_res["total_pixels"],
        affected_pixels=detection_res["affected_pixels"]
    )

    win = get_realtime_comparison_windows()
    demo_leg_score = 0.72 if detection_res["change_percentage"] >= 10.0 else 0.45
    demo_leg_status = "HIGH_ILLEGALITY_SUSPICION" if demo_leg_score >= 0.65 else "MODERATE_SUSPICION_PERMIT_CHECK"
    alert = evaluate_and_generate_alert(
        analysis_id=f"ANL-REF-{dataset_key.upper()[:8]}",
        region_name=selected["region"],
        detection_date=win["p2_end"],
        comparison_period=f"{win['p1_start']} to {win['p2_end']}",
        change_percentage=detection_res["change_percentage"],
        affected_area_ha=area_res["affected_area_ha"],
        method=detection_res["method"],
        illegality_score=demo_leg_score,
        legality_status=demo_leg_status,
        auto_persist=False
    )

    return {
        "dataset_info": selected,
        "meta_early": meta_early,
        "meta_late": meta_late,
        "detection_results": detection_res,
        "area_results": area_res,
        "alert": alert
    }
