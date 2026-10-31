"""
ForestWatch AI - Report and Data Export Module
Generates structured CSV, TXT, and Markdown reports for change detection analyses,
alert records, and system summaries.
"""

import io
import csv
from typing import Dict, Any, List, Optional
import pandas as pd


def generate_change_results_csv(results: Dict[str, Any], metadata: Dict[str, Any]) -> str:
    """Generates a CSV string summarizing change detection metrics."""
    output = io.StringIO()
    writer = csv.writer(output)
    
    writer.writerow(["Metric", "Value", "Unit / Notes"])
    writer.writerow(["Analysis ID", metadata.get("analysis_id", "N/A"), "Unique identifier"])
    writer.writerow(["Region Name", metadata.get("region_name", "N/A"), "Monitored Region"])
    writer.writerow(["Earlier Date", metadata.get("date_earlier", "N/A"), "Baseline acquisition"])
    writer.writerow(["Later Date", metadata.get("date_later", "N/A"), "Target acquisition"])
    writer.writerow(["Detection Method", results.get("method", "N/A"), "Algorithm"])
    writer.writerow(["Detection Threshold", results.get("threshold", 0.0), "Sensitivity cutoff"])
    writer.writerow(["Total Pixels Analyzed", results.get("total_pixels", 0), "Pixels"])
    writer.writerow(["Flagged Changed Pixels", results.get("affected_pixels", 0), "Pixels"])
    writer.writerow(["Change Percentage", f"{results.get('change_percentage', 0.0):.2f}", "%"])
    
    # Real area or unavailable
    if metadata.get("is_georeferenced"):
        writer.writerow(["Estimated Affected Area (ha)", metadata.get("affected_area_ha", 0.0), "Hectares"])
        writer.writerow(["Estimated Affected Area (sq km)", metadata.get("affected_area_sqkm", 0.0), "Square kilometers"])
        writer.writerow(["Total Analyzed Area (ha)", metadata.get("total_area_ha", 0.0), "Hectares"])
        writer.writerow(["Coordinate Reference System", metadata.get("crs", "N/A"), "CRS"])
    else:
        writer.writerow(["Estimated Affected Area", "Geographic area unavailable: georeferenced imagery required", "Requires GeoTIFF"])

    writer.writerow(["Processing Time (s)", results.get("processing_duration_sec", 0.0), "Seconds"])
    writer.writerow(["Data Source", metadata.get("data_source", "Uploaded / Demo Imagery"), "Sensor / Origin"])
    
    return output.getvalue()


def generate_alerts_csv(alerts: List[Dict[str, Any]]) -> str:
    """Generates a CSV string containing all alert records."""
    if not alerts:
        return "alert_id,analysis_id,region_name,detection_date,comparison_period,change_percentage,affected_area_ha,severity,reason,recommended_action,verification_status,created_at\n"
    
    df = pd.DataFrame(alerts)
    return df.to_csv(index=False)


def generate_summary_report_markdown(results: Dict[str, Any], metadata: Dict[str, Any], alert: Optional[Dict[str, Any]] = None) -> str:
    """
    Builds a professional environmental monitoring report in GitHub Markdown format.
    """
    analysis_id = metadata.get("analysis_id", "N/A")
    region = metadata.get("region_name", "Monitored Area")
    d_early = metadata.get("date_earlier", "N/A")
    d_late = metadata.get("date_later", "N/A")
    method = results.get("method", "RGB_DIFFERENCE")
    thresh = results.get("threshold", "N/A")
    pct = results.get("change_percentage", 0.0)
    flagged_px = results.get("affected_pixels", 0)
    total_px = results.get("total_pixels", 0)
    is_geo = metadata.get("is_georeferenced", False)
    area_ha = metadata.get("affected_area_ha")
    area_sqkm = metadata.get("affected_area_sqkm")
    data_source = metadata.get("data_source", "Satellite Imagery")
    duration = results.get("processing_duration_sec", 0.0)

    area_text = f"**{area_ha:.2f} ha** ({area_sqkm:.3f} sq km)" if is_geo and area_ha is not None else "*Geographic area unavailable: georeferenced imagery required (standard RGB).* "

    alert_section = ""
    if alert:
        alert_section = f"""
## Alert Notice
- **Alert ID:** `{alert.get('alert_id')}`
- **Severity Level:** **{alert.get('severity')}**
- **Trigger Reason:** {alert.get('reason')}
- **Recommended Action:** {alert.get('recommended_action')}
- **Verification Status:** {alert.get('verification_status')}
"""
    else:
        alert_section = """
## Alert Notice
- **Status:** No alert triggered (detected change is within baseline threshold).
"""

    report = f"""# ForestWatch AI - Forest Cover Disturbance Report

**Project:** ForestWatch AI - AI-Based Illegal Deforestation Detection & Prevention  
**Report Generated:** {metadata.get('created_at', 'Current Session')}  
**Analysis ID:** `{analysis_id}`  

---

## Executive Summary
A digital surface comparison was conducted for **{region}** comparing acquisitions from **{d_early}** to **{d_late}**.
The automated pipeline flagged **{pct:.2f}%** of analyzed pixels ({flagged_px:,} of {total_px:,} pixels) as exhibiting potential canopy disturbance.

- **Monitored Region:** {region}
- **Comparison Period:** {d_early} to {d_late}
- **Data Source:** {data_source}
- **Detection Algorithm:** `{method}`
- **Sensitivity Threshold:** `{thresh}`
- **Processing Time:** {duration:.2f} seconds

## Surface & Area Metrics
- **Total Pixels Analyzed:** {total_px:,}
- **Pixels Flagged as Changed:** {flagged_px:,}
- **Change Proportion:** {pct:.2f}%
- **Estimated Ground Surface Area Affected:** {area_text}
- **Geospatial Reference:** {metadata.get('crs', 'Non-georeferenced coordinate space')}

{alert_section}

---

## Important Scientific Limitations & Protocol
1. **Indicator Only:** Visual difference anomalies and vegetation index reductions represent potential canopy disturbance; they do not independently prove deforestation or illegal activity.
2. **Field Verification:** Ground truth inspection or airborne high-resolution survey is mandatory prior to legal enforcement actions.
3. **Phenology & Artifacts:** Seasonal canopy leaf-drop, agricultural crop cycles, and atmospheric haze can contribute to surface reflectance variance.
4. **Coordinate Accuracy:** Ground area is calculated solely when rigorous georeferenced metadata (GeoTIFF) is supplied. Unreferenced images report pixel metrics only.

*Report produced automatically by ForestWatch AI Autonomous Monitoring System.*
"""
    return report
