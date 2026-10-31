"""
ForestWatch AI - Forest-Change Detection Workspace
Module 2: Real Image Difference & Multispectral NDVI Pipelines,
Geospatial Area Calculation, and Downloadable Result Exports.
"""

import os
import uuid
import streamlit as st
import numpy as np
from PIL import Image

from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header
from modules.change_detection import detect_rgb_difference, detect_ndvi_change
from modules.area_calculation import calculate_affected_area
from modules.alert_generation import evaluate_and_generate_alert
from modules.image_processing import (
    load_image_as_array,
    normalize_to_uint8,
    array_to_png_bytes
)
from modules.database import save_analysis
from modules.report_generation import (
    generate_change_results_csv,
    generate_summary_report_markdown
)

st.set_page_config(
    page_title="Change Detection | ForestWatch AI",
    page_icon="🔍",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("Forest-Change Detection Pipeline", "Module 2: Pixel-Level Difference & Multispectral Canopy Disturbance Analysis")

# Check if imagery is in session state or fallback to default sample
samples_dir = "data/samples"
default_early = os.path.join(samples_dir, "demo_sentinel2_2023_melghat.tif")
default_late = os.path.join(samples_dir, "demo_sentinel2_2024_melghat.tif")

# Fallback to PNG if GeoTIFF not present
if not os.path.exists(default_early):
    default_early = os.path.join(samples_dir, "demo_forest_2023_early.png")
    default_late = os.path.join(samples_dir, "demo_forest_2024_late.png")

if "loaded_early_array" not in st.session_state or st.session_state["loaded_early_array"] is None:
    arr_e, meta_e = load_image_as_array(default_early)
    arr_l, meta_l = load_image_as_array(default_late)
    st.session_state["loaded_early_array"] = arr_e
    st.session_state["loaded_late_array"] = arr_l
    st.session_state["active_dataset_metadata"] = {
        "region_name": "Melghat Tiger Reserve, Maharashtra (Sample)",
        "date_earlier": "2023-03-15",
        "date_later": "2024-03-20",
        "data_source": "Sentinel-2 (Simulated Demonstration)",
        "meta_early": meta_e,
        "meta_late": meta_l
    }

arr_early = st.session_state["loaded_early_array"]
arr_late = st.session_state["loaded_late_array"]
active_meta = st.session_state.get("active_dataset_metadata", {})

# Metadata information banner
st.markdown(f"""
<div style="background: white; border: 1px solid #cbd5e1; border-radius: 6px; padding: 12px 16px; margin-bottom: 20px;">
    <b>Active Target:</b> {active_meta.get('region_name', 'Monitoring Area')} &nbsp;|&nbsp;
    <b>Baseline:</b> {active_meta.get('date_earlier', 'T1')} &nbsp;|&nbsp;
    <b>Target:</b> {active_meta.get('date_later', 'T2')} &nbsp;|&nbsp;
    <b>Data Source:</b> {active_meta.get('data_source', 'Satellite Imagery')} &nbsp;|&nbsp;
    <b>Channels:</b> {arr_early.shape[2] if arr_early is not None and arr_early.ndim >= 3 else 1} Bands
</div>
""", unsafe_allow_html=True)

# Parameter configuration
col_p1, col_p2, col_p3 = st.columns([2, 2, 1])

with col_p1:
    method = st.radio(
        "Select Detection Approach",
        ["APPROACH A: RGB Image Difference", "APPROACH B: Multispectral Vegetation Index (NDVI)"],
        help="RGB Difference calculates Euclidean color shifts. NDVI calculates canopy chlorophyll and biomass loss using NIR/Red bands."
    )

with col_p2:
    if "RGB" in method:
        diff_threshold = st.slider(
            "Change Sensitivity Threshold",
            min_value=5.0,
            max_value=90.0,
            value=30.0,
            step=1.0,
            help="Higher values flag only strong visual alterations. Lower values are more sensitive."
        )
        filter_noise = st.checkbox("Apply Morphological Noise Filter", value=True, help="Eliminates isolated 1-pixel sensor artifacts.")
    else:
        num_channels = arr_early.shape[2] if arr_early is not None and arr_early.ndim >= 3 else 1
        if num_channels < 4:
            st.warning("⚠️ Current active image has fewer than 4 bands. Multispectral NDVI requires Near-Infrared (Band 4+). Standard 3-band RGB cannot compute true NIR NDVI.")
        ndvi_threshold = st.slider(
            "NDVI Drop Threshold (dNDVI)",
            min_value=0.05,
            max_value=0.60,
            value=0.20,
            step=0.05,
            help="Threshold for vegetation loss: dNDVI = NDVI_earlier - NDVI_later > Threshold."
        )
        filter_noise = st.checkbox("Apply Morphological Noise Filter", value=True)

with col_p3:
    st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
    run_btn = st.button("⚡ Run Analysis", type="primary", use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

st.markdown("---")

# Execution trigger
if run_btn or st.session_state.get("current_analysis") is None:
    with st.spinner("Executing change-detection pipeline..."):
        if "RGB" in method:
            res = detect_rgb_difference(
                arr_early,
                arr_late,
                threshold=diff_threshold,
                filter_noise=filter_noise
            )
        else:
            res = detect_ndvi_change(
                arr_early,
                arr_late,
                ndvi_drop_threshold=ndvi_threshold,
                nir_band_idx=3,
                red_band_idx=0,
                filter_noise=filter_noise
            )

        if not res["success"]:
            st.error(f"❌ Analysis failed: {res.get('error')}")
        else:
            # Calculate physical area using geospatial metadata
            meta_source = active_meta.get("meta_early", {})
            area_res = calculate_affected_area(
                metadata=meta_source,
                total_pixels=res["total_pixels"],
                affected_pixels=res["affected_pixels"]
            )

            # Store in session state
            analysis_id = f"ANL-{uuid.uuid4().hex[:8].upper()}"
            analysis_meta = {
                "analysis_id": analysis_id,
                "region_name": active_meta.get("region_name", "Monitored Region"),
                "date_earlier": active_meta.get("date_earlier", "2023-01-01"),
                "date_later": active_meta.get("date_later", "2024-01-01"),
                "comparison_period": f"{active_meta.get('date_earlier')} to {active_meta.get('date_later')}",
                "method": res["method"],
                "threshold": res["threshold"],
                "change_percentage": res["change_percentage"],
                "affected_pixels": res["affected_pixels"],
                "total_pixels": res["total_pixels"],
                "affected_area_ha": area_res["affected_area_ha"],
                "affected_area_sqkm": area_res["affected_area_sqkm"],
                "total_area_ha": area_res["total_area_ha"],
                "is_georeferenced": 1 if area_res["is_georeferenced"] else 0,
                "data_source": active_meta.get("data_source", "Satellite Imagery"),
                "processing_duration_sec": res["processing_duration_sec"],
                "crs": area_res["crs"],
                "created_at": None
            }

            # Evaluate alert and persist
            alert = evaluate_and_generate_alert(
                analysis_id=analysis_id,
                region_name=analysis_meta["region_name"],
                detection_date=analysis_meta["date_later"],
                comparison_period=analysis_meta["comparison_period"],
                change_percentage=res["change_percentage"],
                affected_area_ha=area_res["affected_area_ha"],
                method=res["method"],
                auto_persist=True
            )

            # Save analysis to database
            save_analysis(analysis_meta)

            st.session_state["current_analysis"] = res
            st.session_state["current_metadata"] = analysis_meta
            st.session_state["current_alert"] = alert

# Render Results
if st.session_state.get("current_analysis") and st.session_state["current_analysis"].get("success"):
    res = st.session_state["current_analysis"]
    meta = st.session_state["current_metadata"]
    alert = st.session_state.get("current_alert")

    # Metrics Summary Row
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Pixels Flagged as Changed", f"{res['affected_pixels']:,}", f"of {res['total_pixels']:,} px")
    with m2:
        st.metric("Canopy Change Proportion", f"{res['change_percentage']:.2f}%", help="Percentage of analyzed pixels exceeding threshold")
    with m3:
        if meta.get("is_georeferenced") and meta.get("affected_area_ha") is not None:
            st.metric("Estimated Affected Area", f"{meta['affected_area_ha']:.2f} ha", f"{meta.get('affected_area_sqkm', 0):.3f} sq km")
        else:
            st.metric("Estimated Affected Area", "Unavailable", "Georeferencing required")
    with m4:
        st.metric("Processing Time", f"{res['processing_duration_sec']:.3f} s", f"Algorithm: {res['method']}")

    if not meta.get("is_georeferenced"):
        st.caption("ℹ️ *Note: Area calculation requires georeferenced GeoTIFF imagery with CRS metadata. Standard RGB uploads report pixel metrics only.*")

    # Alert Banner if triggered
    if alert:
        sev = alert.get("severity", "LOW")
        sev_color = "#dc2626" if sev == "HIGH" else ("#d97706" if sev == "MEDIUM" else "#2563eb")
        st.markdown(f"""
        <div style="background: white; border-left: 5px solid {sev_color}; border-radius: 6px; padding: 14px 18px; margin: 15px 0; box-shadow: 0 1px 3px rgba(0,0,0,0.08);">
            <b style="color: {sev_color}; font-size: 15px;">🚨 ALERT GENERATED: {alert.get('alert_id')} ({sev} SEVERITY)</b><br>
            <span style="color: #334155; font-size: 13px;">{alert.get('reason')}</span><br>
            <span style="color: #1b5e20; font-size: 12px; font-weight: 600;">Recommended Action:</span>
            <span style="color: #475569; font-size: 12px;">{alert.get('recommended_action')}</span>
        </div>
        """, unsafe_allow_html=True)

    # Visual Inspection Panels
    st.subheader("🖼️ Visual Comparison & Disturbance Maps")
    
    col_v1, col_v2, col_v3 = st.columns(3)
    with col_v1:
        st.markdown("**1. Baseline Image (Earlier)**")
        st.image(res["aligned_early"], caption=f"Baseline: {meta.get('date_earlier')}", use_container_width=True)

    with col_v2:
        st.markdown("**2. Target Image (Later)**")
        st.image(res["aligned_late"], caption=f"Target: {meta.get('date_later')}", use_container_width=True)

    with col_v3:
        st.markdown("**3. Difference Map**")
        st.image(res["diff_image"], caption="Absolute Magnitude Difference", use_container_width=True)

    col_v4, col_v5 = st.columns(2)
    with col_v4:
        st.markdown("**4. Thresholded Binary Change Mask**")
        st.image(res["change_mask"], caption=f"Change Mask (Threshold: {res['threshold']})", use_container_width=True)

    with col_v5:
        st.markdown("**5. Highlighted Disturbance Overlay**")
        st.image(res["overlay_image"], caption="Canopy Loss Highlight (Red)", use_container_width=True)

    st.markdown("---")

    # Data Export Section
    st.subheader("💾 Export Analysis Results & Reports")
    c_dl1, c_dl2, c_dl3, c_dl4 = st.columns(4)

    with c_dl1:
        mask_bytes = array_to_png_bytes(res["change_mask"])
        st.download_button(
            "📥 Change Mask (PNG)",
            data=mask_bytes,
            file_name=f"change_mask_{meta.get('analysis_id')}.png",
            mime="image/png",
            use_container_width=True
        )

    with c_dl2:
        overlay_bytes = array_to_png_bytes(res["overlay_image"])
        st.download_button(
            "📥 Highlight Overlay (PNG)",
            data=overlay_bytes,
            file_name=f"overlay_{meta.get('analysis_id')}.png",
            mime="image/png",
            use_container_width=True
        )

    with c_dl3:
        csv_text = generate_change_results_csv(res, meta)
        st.download_button(
            "📊 Results Summary (CSV)",
            data=csv_text,
            file_name=f"results_{meta.get('analysis_id')}.csv",
            mime="text/csv",
            use_container_width=True
        )

    with c_dl4:
        report_md = generate_summary_report_markdown(res, meta, alert)
        st.download_button(
            "📄 Disturbance Report (MD)",
            data=report_md,
            file_name=f"report_{meta.get('analysis_id')}.md",
            mime="text/markdown",
            use_container_width=True
        )
