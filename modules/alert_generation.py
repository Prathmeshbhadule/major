"""
ForestWatch AI - Alert Generation Module
Evaluates forest change detection results against configurable thresholds
and generates structured alerts with severity levels (LOW, MEDIUM, HIGH).
Adheres strictly to scientific integrity: never declares confirmed illegal deforestation
based purely on visual difference; emphasizes field verification.
"""

import uuid
from datetime import datetime
from typing import Dict, Any, Optional, List
import logging

from modules.database import save_alert, get_all_alerts, update_alert_status

logger = logging.getLogger("ForestWatch.AlertGeneration")


def evaluate_and_generate_alert(
    analysis_id: str,
    region_name: str,
    detection_date: str,
    comparison_period: str,
    change_percentage: float,
    affected_area_ha: Optional[float] = None,
    method: str = "RGB_DIFFERENCE",
    min_change_threshold: float = 3.0,
    medium_severity_threshold: float = 8.0,
    high_severity_threshold: float = 20.0,
    illegality_score: Optional[float] = None,
    legality_status: Optional[str] = None,
    auto_persist: bool = True
) -> Optional[Dict[str, Any]]:
    """
    Evaluates whether an analysis result exceeds alert thresholds.
    If change_percentage < min_change_threshold, returns None (no alert needed).
    Otherwise returns a structured alert dictionary and optionally persists to SQLite.
    """
    if change_percentage < min_change_threshold:
        logger.info(
            "Change percentage (%.2f%%) is below minimum alert trigger threshold (%.2f%%). No alert generated.",
            change_percentage, min_change_threshold
        )
        return None

    # Determine severity level
    if change_percentage >= high_severity_threshold:
        severity = "HIGH"
        reason = (
            f"High canopy disturbance detected ({change_percentage:.1f}% change). "
            f"Significant surface anomaly exceeding high threshold ({high_severity_threshold}%)."
        )
        recommended_action = (
            "Prompt ground-truth inspection and ranger patrol dispatch recommended. "
            "Inspect recent logging/clearing concessions in the vicinity."
        )
    elif change_percentage >= medium_severity_threshold:
        severity = "MEDIUM"
        reason = (
            f"Moderate surface alteration detected ({change_percentage:.1f}% change). "
            f"Disturbance exceeds baseline monitoring threshold ({medium_severity_threshold}%)."
        )
        recommended_action = (
            "Detailed secondary review recommended. Correlate with historical seasonal trends "
            "and schedule remote sensing verification within 48 hours."
        )
    else:
        severity = "LOW"
        reason = (
            f"Minor surface variation detected ({change_percentage:.1f}% change). "
            f"Slight anomaly exceeding minimal threshold ({min_change_threshold}%)."
        )
        recommended_action = (
            "Log event for periodic observation. Verify whether change is attributable "
            "to seasonal phenology, agricultural cycling, or cloud edge artifacts."
        )

    # Area explanation
    area_desc = f"{affected_area_ha:.2f} ha" if (affected_area_ha is not None and affected_area_ha > 0) else "Geographic area unavailable (pixel estimate)"

    alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
    now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

    legality_note = ""
    if illegality_score is not None and legality_status:
        legality_note = f" Legality screening: {legality_status} (suspicion score {illegality_score:.2f})."

    alert_data = {
        "alert_id": alert_id,
        "analysis_id": analysis_id,
        "region_name": region_name,
        "detection_date": detection_date,
        "comparison_period": comparison_period,
        "change_percentage": float(change_percentage),
        "affected_area_ha": affected_area_ha,
        "severity": severity,
        "reason": f"Potential forest-cover loss detected. {reason}{legality_note}",
        "recommended_action": recommended_action,
        "verification_status": "PENDING",
        "illegality_score": float(illegality_score) if illegality_score is not None else None,
        "legality_status": legality_status or "UNSCREENED",
        "created_at": now_str
    }

    if auto_persist:
        saved = save_alert(alert_data)
        if saved:
            logger.info("Alert %s (%s) saved to database.", alert_id, severity)
        else:
            logger.warning("Failed to persist alert %s to database.", alert_id)

    return alert_data


def list_alerts(
    severity: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100
) -> List[Dict[str, Any]]:
    """Fetches stored alerts with optional filtering."""
    return get_all_alerts(severity_filter=severity, status_filter=status, limit=limit)


def review_alert(alert_id: str, new_status: str) -> bool:
    """Updates verification status for an alert (e.g. UNDER_REVIEW, VERIFIED_LEGAL, CONFIRMED_ANOMALY, FALSE_POSITIVE)."""
    valid_statuses = ["PENDING", "UNDER_REVIEW", "VERIFIED_LEGAL", "CONFIRMED_ANOMALY", "FALSE_POSITIVE"]
    if new_status.upper() not in valid_statuses:
        logger.error("Invalid status '%s'. Must be one of: %s", new_status, valid_statuses)
        return False
    return update_alert_status(alert_id, new_status.upper())
