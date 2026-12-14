"""
Automated Tests for ForestGuard AI 5-Parameter Illegality Screening Engine,
Alert Persistence Migration, and Multi-Factor Scoring Logic.
"""

import sqlite3
import pytest
import geopandas as gpd
from shapely.geometry import box, Polygon

from src.legality_screening import IllegalityScreeningEngine
from modules.database import init_db, save_alert, get_all_alerts
from modules.alert_generation import evaluate_and_generate_alert


def test_rectangularity_square_vs_irregular():
    """Square clearings should score ~1.0 while irregular L-shapes score substantially lower."""
    engine = IllegalityScreeningEngine(permits_path="nonexistent_permits.geojson")

    square = box(0, 0, 100, 100)
    l_shape = Polygon([
        (0, 0), (100, 0), (100, 10),
        (10, 10), (10, 100), (0, 100), (0, 0)
    ])

    rect_sq = engine.compute_rectangularity(square)
    rect_irr = engine.compute_rectangularity(l_shape)

    assert rect_sq == pytest.approx(1.0, abs=1e-6)
    assert rect_irr < 0.30
    assert engine.compute_rectangularity(None) == 0.0


def test_permit_geojson_overlap_marks_permitted():
    """Disturbance overlapping an approved clearance permit must be flagged as PERMITTED_ACTIVITY."""
    engine = IllegalityScreeningEngine(permits_path="nonexistent_permits.geojson")

    dist_gdf = gpd.GeoDataFrame(
        [{
            "region_id": "DIST-001",
            "area_ha": 4.0,
            "protected_area_intersection": "Potential disturbance within mapped protected area (Core)",
            "geometry": box(77.18, 21.42, 77.19, 21.43)
        }],
        crs="EPSG:4326"
    )
    permits_gdf = gpd.GeoDataFrame(
        [{
            "permit_id": "PARIVESH-2026-09",
            "geometry": box(77.17, 21.41, 77.20, 21.44)
        }],
        crs="EPSG:4326"
    )

    result = engine.evaluate_disturbances(
        dist_gdf,
        gee_context={
            "tree_cover_pct": 88.0,
            "cropland_pct": 2.0,
            "has_active_fire": False,
            "firms_fire_hotspots": 0,
            "dominant_land_cover": "Tree Cover / Forest"
        },
        permits_gdf=permits_gdf
    )

    row = result.iloc[0]
    assert bool(row["permit_overlap"]) is True
    assert row["legality_screening_status"] == "PERMITTED_ACTIVITY"
    assert row["illegality_suspicion_score"] <= 0.25


def test_high_suspicion_vs_natural_or_agricultural():
    """Core PA + dense forest + no fire + rectangular patch should score HIGH; cropland + fire should score LIKELY_NATURAL_OR_AGRICULTURAL."""
    engine = IllegalityScreeningEngine(permits_path="nonexistent_permits.geojson")

    core_square = gpd.GeoDataFrame(
        [{
            "region_id": "DIST-CORE-01",
            "area_ha": 6.5,
            "protected_area_intersection": "Potential disturbance within mapped protected area (Core)",
            "geometry": box(77.18, 21.42, 77.19, 21.43)
        }],
        crs="EPSG:4326"
    )

    res_high = engine.evaluate_disturbances(
        core_square,
        gee_context={
            "tree_cover_pct": 85.0,
            "cropland_pct": 4.0,
            "has_active_fire": False,
            "firms_fire_hotspots": 0,
            "dominant_land_cover": "Tree Cover / Forest"
        }
    )
    high_row = res_high.iloc[0]
    assert high_row["illegality_suspicion_score"] >= 0.70
    assert high_row["legality_screening_status"] == "HIGH_ILLEGALITY_SUSPICION"
    assert "No active fire" in str(high_row["fire_hotspot_detected"])

    outside_l = gpd.GeoDataFrame(
        [{
            "region_id": "DIST-AGRI-01",
            "area_ha": 1.2,
            "protected_area_intersection": "Potential disturbance outside mapped protected area",
            "geometry": Polygon([
                (77.18, 21.42), (77.19, 21.42), (77.19, 21.421),
                (77.181, 21.421), (77.181, 21.43), (77.18, 21.43), (77.18, 21.42)
            ])
        }],
        crs="EPSG:4326"
    )

    res_low = engine.evaluate_disturbances(
        outside_l,
        gee_context={
            "tree_cover_pct": 12.0,
            "cropland_pct": 74.0,
            "has_active_fire": True,
            "firms_fire_hotspots": 4,
            "dominant_land_cover": "Cropland"
        }
    )
    low_row = res_low.iloc[0]
    assert low_row["legality_screening_status"] == "LIKELY_NATURAL_OR_AGRICULTURAL"
    assert low_row["illegality_suspicion_score"] < high_row["illegality_suspicion_score"]

    summary = engine.summarize_legality(res_high)
    assert summary["high_suspicion_count"] == 1
    assert summary["top_status"] == "HIGH_ILLEGALITY_SUSPICION"


def test_database_migration_and_alert_legality_persistence(tmp_path):
    """Legacy DBs missing legality columns should migrate cleanly and store illegality fields on alerts."""
    db_file = str(tmp_path / "test_legality.db")

    # Simulate legacy alerts table without illegality columns
    conn = sqlite3.connect(db_file)
    conn.execute("""
        CREATE TABLE alerts (
            alert_id TEXT PRIMARY KEY,
            analysis_id TEXT,
            region_name TEXT NOT NULL,
            detection_date TEXT NOT NULL,
            comparison_period TEXT,
            change_percentage REAL NOT NULL,
            affected_area_ha REAL,
            severity TEXT NOT NULL,
            reason TEXT NOT NULL,
            recommended_action TEXT NOT NULL,
            verification_status TEXT DEFAULT 'PENDING',
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

    # init_db should safely add illegality_score and legality_status
    init_db(db_file)

    alert = evaluate_and_generate_alert(
        analysis_id="ANL-LEG-TEST",
        region_name="Melghat Core Quadrant",
        detection_date="2026-12-01",
        comparison_period="2026-09-01 to 2026-12-01",
        change_percentage=18.5,
        affected_area_ha=12.4,
        method="NDVI_DIFFERENCE",
        illegality_score=0.84,
        legality_status="HIGH_ILLEGALITY_SUSPICION",
        auto_persist=False
    )

    assert alert is not None
    assert alert["illegality_score"] == pytest.approx(0.84, abs=1e-4)
    assert alert["legality_status"] == "HIGH_ILLEGALITY_SUSPICION"
    assert save_alert(alert, db_path=db_file) is True

    alerts = get_all_alerts(db_path=db_file)
    assert len(alerts) == 1
    assert alerts[0]["illegality_score"] == pytest.approx(0.84, abs=1e-4)
    assert alerts[0]["legality_status"] == "HIGH_ILLEGALITY_SUSPICION"
