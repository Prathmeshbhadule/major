"""
Test Suite: Alert Generation & Persistence
Verifies threshold triggers, severity level assignment (LOW, MEDIUM, HIGH),
scientific non-criminal wording, and SQLite persistence.
"""

import pytest
import os
from modules.alert_generation import evaluate_and_generate_alert, list_alerts, review_alert
from modules.database import init_db, get_all_alerts


@pytest.fixture
def temp_db(tmp_path):
    """Provides a fresh isolated temporary SQLite database for testing."""
    db_file = str(tmp_path / "test_forestwatch.db")
    init_db(db_file)
    return db_file


def test_no_alert_when_change_below_threshold(temp_db):
    """Tests that no alert is triggered if change percentage is under minimal threshold."""
    alert = evaluate_and_generate_alert(
        analysis_id="TEST-01",
        region_name="Test Forest",
        detection_date="2024-01-01",
        comparison_period="2023 to 2024",
        change_percentage=1.2,  # Below 3.0% threshold
        min_change_threshold=3.0,
        auto_persist=False
    )
    assert alert is None


def test_low_severity_alert_generation(temp_db):
    """Tests alert generation for small disturbance (LOW severity)."""
    alert = evaluate_and_generate_alert(
        analysis_id="TEST-02",
        region_name="Test Forest",
        detection_date="2024-01-01",
        comparison_period="2023 to 2024",
        change_percentage=5.5,
        min_change_threshold=3.0,
        medium_severity_threshold=8.0,
        high_severity_threshold=20.0,
        auto_persist=False
    )
    assert alert is not None
    assert alert["severity"] == "LOW"
    assert "Potential forest-cover loss detected" in alert["reason"]
    assert "observation" in alert["recommended_action"].lower()


def test_high_severity_alert_generation(temp_db):
    """Tests alert generation for significant canopy clearance (HIGH severity)."""
    alert = evaluate_and_generate_alert(
        analysis_id="TEST-03",
        region_name="Test Forest Core",
        detection_date="2024-01-01",
        comparison_period="2023 to 2024",
        change_percentage=24.5,  # Exceeds 20.0%
        affected_area_ha=150.0,
        min_change_threshold=3.0,
        medium_severity_threshold=8.0,
        high_severity_threshold=20.0,
        auto_persist=False
    )
    assert alert is not None
    assert alert["severity"] == "HIGH"
    assert "High canopy disturbance" in alert["reason"]
    assert "patrol" in alert["recommended_action"].lower() or "inspection" in alert["recommended_action"].lower()
