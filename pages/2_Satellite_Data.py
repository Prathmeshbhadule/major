"""
ForestWatch AI - Satellite Data Acquisition Page
Supports local image upload (PNG, JPG, GeoTIFF), bundled sample catalog loading,
and optional Google Earth Engine Sentinel-2 acquisition with graceful fallbacks.
"""

import os
import streamlit as st
from PIL import Image
import numpy as np

from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header
from modules.satellite_data import (
    get_image_file_summary,
    check_gee_status,
    query_sentinel2_gee,
    list_sample_datasets
)
from modules.image_processing import load_image_as_array
from modules.map_visualization import DEMO_REGIONS

st.set_page_config(
    page_title="Satellite Data | ForestWatch AI",
    page_icon="🛰️",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("Satellite Data Acquisition", "Module 1: Ingest, Validate & Manage Multi-Temporal Imagery")

tab_upload, tab_samples, tab_gee = st.tabs([
    "📤 Upload Local Imagery",
    "📦 Bundled Demonstration Datasets",
    "🛰️ Google Earth Engine (Sentinel-2)"
])

# ==========================================
# TAB 1: UPLOAD LOCAL IMAGERY
# ==========================================
with tab_upload:
    st.markdown("Upload satellite or aerial images for two different observation dates. Supported formats: **GeoTIFF (.tif, .tiff)**, **PNG**, and **JPEG**.")

    col_meta1, col_meta2 = st.columns(2)
    with col_meta1:
        upload_region_name = st.text_input("Monitoring Region Name", value="Monitored Forest Sector A", help="Enter descriptive name for the geographic area.")
    with col_meta2:
        upload_sensor = st.selectbox("Sensor / Source", ["Sentinel-2 MSI", "Landsat 8/9", "PlanetScope", "Unmanned Aerial Vehicle (UAV)", "Generic RGB Imagery"])

    col_u1, col_u2 = st.columns(2)

    with col_u1:
        st.markdown("#### 1️⃣ Earlier Image (Baseline)")
        date_early = st.date_input("Acquisition Date (Earlier)", key="upload_date_early")
        file_early = st.file_uploader("Upload Earlier Image", type=["png", "jpg", "jpeg", "tif", "tiff"], key="uploader_early")

        if file_early is not None:
            summary_early = get_image_file_summary(file_early, file_early.name)
            if summary_early["is_valid"]:
                st.success(f"✅ Valid image: {summary_early['width']}×{summary_early['height']} px | {summary_early['channels']} channels | {summary_early['format']}")
                if summary_early["has_geospatial_metadata"]:
                    st.info(f"🌐 Georeferenced: CRS={summary_early['crs']}")
                else:
                    st.caption("ℹ️ Standard image (no embedded geospatial coordinates).")
                
                # Preview
                try:
                    img_arr, _ = load_image_as_array(file_early)
                    if img_arr is not None:
                        preview_early = img_arr[:, :, :3].astype(np.uint8) if img_arr.shape[2] >= 3 else img_arr[:, :, 0].astype(np.uint8)
                        st.image(preview_early, caption=f"Earlier Image: {file_early.name}", use_container_width=True)
                except Exception as e:
                    st.warning(f"Preview unavailable: {str(e)}")
            else:
                st.error(f"❌ {summary_early['status_message']}")

    with col_u2:
        st.markdown("#### 2️⃣ Later Image (Target)")
        date_late = st.date_input("Acquisition Date (Later)", key="upload_date_late")
        file_late = st.file_uploader("Upload Later Image", type=["png", "jpg", "jpeg", "tif", "tiff"], key="uploader_late")

        if file_late is not None:
            summary_late = get_image_file_summary(file_late, file_late.name)
            if summary_late["is_valid"]:
                st.success(f"✅ Valid image: {summary_late['width']}×{summary_late['height']} px | {summary_late['channels']} channels | {summary_late['format']}")
                if summary_late["has_geospatial_metadata"]:
                    st.info(f"🌐 Georeferenced: CRS={summary_late['crs']}")
                else:
                    st.caption("ℹ️ Standard image (no embedded geospatial coordinates).")
                
                # Preview
                try:
                    img_arr, _ = load_image_as_array(file_late)
                    if img_arr is not None:
                        preview_late = img_arr[:, :, :3].astype(np.uint8) if img_arr.shape[2] >= 3 else img_arr[:, :, 0].astype(np.uint8)
                        st.image(preview_late, caption=f"Later Image: {file_late.name}", use_container_width=True)
                except Exception as e:
                    st.warning(f"Preview unavailable: {str(e)}")
            else:
                st.error(f"❌ {summary_late['status_message']}")

    if file_early is not None and file_late is not None:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("➡️ Load Uploaded Images into Change Detection", type="primary", use_container_width=True):
            with st.spinner("Processing image pair..."):
                arr_early, meta_early = load_image_as_array(file_early)
                arr_late, meta_late = load_image_as_array(file_late)
                
                st.session_state["loaded_early_array"] = arr_early
                st.session_state["loaded_late_array"] = arr_late
                st.session_state["active_dataset_metadata"] = {
                    "region_name": upload_region_name,
                    "date_earlier": str(date_early),
                    "date_later": str(date_late),
                    "data_source": upload_sensor,
                    "meta_early": meta_early,
                    "meta_late": meta_late
                }
                st.success("Images loaded successfully into memory! Switching to Change Detection...")
                st.switch_page("pages/3_Change_Detection.py")


# ==========================================
# TAB 2: BUNDLED DEMO DATASETS
# ==========================================
with tab_samples:
    st.markdown("Use verified offline demonstration datasets bundled with the project. No internet connection or API keys required.")

    sample_catalog = list_sample_datasets()
    if sample_catalog:
        options = {d["name"]: d for d in sample_catalog}
        selected_name = st.selectbox("Select Demonstration Dataset", list(options.keys()))
        selected_dataset = options[selected_name]

        # Dataset info card
        st.markdown(f"""
        <div style="background: white; border: 1px solid #e2e8f0; border-radius: 8px; padding: 16px; margin: 10px 0 20px 0;">
            <h4 style="margin: 0 0 8px 0; color: #1b5e20;">{selected_dataset['name']}</h4>
            <p style="margin: 4px 0; color: #475569;"><b>Region:</b> {selected_dataset['region']}</p>
            <p style="margin: 4px 0; color: #475569;"><b>Format:</b> {selected_dataset['format']} &nbsp;|&nbsp; <b>Resolution:</b> {selected_dataset['resolution']}</p>
            <p style="margin: 4px 0; color: #475569;"><b>CRS:</b> {selected_dataset['crs']} &nbsp;|&nbsp; <b>Georeferenced:</b> {'Yes' if selected_dataset['is_georeferenced'] else 'No (Pixel Coordinates)'}</p>
            <p style="margin: 4px 0; color: #475569;"><b>Comparison Period:</b> {selected_dataset['date_earlier']} to {selected_dataset['date_later']}</p>
            <p style="margin: 6px 0 0 0; font-size: 13px; color: #64748b;"><i>{selected_dataset['description']}</i></p>
        </div>
        """, unsafe_allow_html=True)

        col_s1, col_s2 = st.columns(2)
        early_path = os.path.join("data/samples", selected_dataset["earlier_file"])
        late_path = os.path.join("data/samples", selected_dataset["later_file"])

        with col_s1:
            st.markdown(f"**Baseline Image ({selected_dataset['date_earlier']})**")
            arr_e, _ = load_image_as_array(early_path)
            if arr_e is not None:
                rgb_e = arr_e[:, :, :3].astype(np.uint8) if arr_e.shape[2] >= 3 else arr_e[:, :, 0].astype(np.uint8)
                st.image(rgb_e, caption=f"Baseline: {selected_dataset['date_earlier']}", use_container_width=True)

        with col_s2:
            st.markdown(f"**Target Image ({selected_dataset['date_later']})**")
            arr_l, _ = load_image_as_array(late_path)
            if arr_l is not None:
                rgb_l = arr_l[:, :, :3].astype(np.uint8) if arr_l.shape[2] >= 3 else arr_l[:, :, 0].astype(np.uint8)
                st.image(rgb_l, caption=f"Target: {selected_dataset['date_later']}", use_container_width=True)

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🚀 Load This Dataset into Change Detection", type="primary", use_container_width=True):
            st.session_state["selected_dataset_id"] = selected_dataset["id"]
            st.session_state["loaded_early_array"] = arr_e
            st.session_state["loaded_late_array"] = arr_l
            st.session_state["active_dataset_metadata"] = {
                "region_name": selected_dataset["region"],
                "date_earlier": selected_dataset["date_earlier"],
                "date_later": selected_dataset["date_later"],
                "data_source": selected_dataset["format"],
                "sample_info": selected_dataset
            }
            st.success(f"Loaded '{selected_dataset['name']}'! Navigating to Change Detection...")
            st.switch_page("pages/3_Change_Detection.py")
    else:
        st.warning("No demonstration datasets found in `data/samples/`. Run sample generator or load images.")


# ==========================================
# TAB 3: GOOGLE EARTH ENGINE INTEGRATION
# ==========================================
with tab_gee:
    st.markdown("### 🛰️ Sentinel-2 Surface Reflectance via Google Earth Engine")
    st.markdown("""
    ForestWatch AI is architected to query **Sentinel-2 MSI Level-2A (COPERNICUS/S2_SR_HARMONIZED)** multispectral imagery
    with cloud filtering, atmospheric correction, and median compositing.
    """)

    is_gee_ready, gee_msg, gee_details = check_gee_status()

    if is_gee_ready:
        st.success(f"🟢 {gee_msg}")
    else:
        st.warning(f"🟡 {gee_msg}")

    st.markdown("#### Satellite Query Parameters")
    c_gee1, c_gee2 = st.columns(2)
    with c_gee1:
        gee_region = st.selectbox("Region of Interest (Demonstration)", list(DEMO_REGIONS.keys()))
        reg_info = DEMO_REGIONS[gee_region]
        st.caption(f"Coordinates: {reg_info['lat']}° N, {reg_info['lon']}° E | Extent: {reg_info['bounds']}")
        cloud_thresh = st.slider("Max Cloud Cover Filter (%)", min_value=1, max_value=50, value=15)

    with c_gee2:
        gee_d_start = st.date_input("Query Start Date", key="gee_start")
        gee_d_end = st.date_input("Query End Date", key="gee_end")

    if st.button("🔍 Query Sentinel-2 Satellite Catalog", use_container_width=True):
        with st.spinner("Connecting to Google Earth Engine satellite catalog..."):
            success, query_msg, data = query_sentinel2_gee(
                bbox=[reg_info["bounds"][0][1], reg_info["bounds"][0][0], reg_info["bounds"][1][1], reg_info["bounds"][1][0]],
                start_date=str(gee_d_start),
                end_date=str(gee_d_end),
                max_cloud_percentage=cloud_thresh
            )
            if success:
                st.success(f"Satellite Data Retrieved: {query_msg}")
            else:
                st.error(query_msg)
                st.info("""
                **How to configure live Google Earth Engine:**
                1. Create a Google Cloud Project with Earth Engine API enabled at https://console.cloud.google.com.
                2. Run `earthengine authenticate` in your command line.
                3. Set `EE_PROJECT_ID=your-project-id` in your `.env` file or environment variables.
                4. For autonomous servers, configure a Service Account with a private key JSON.
                """)
