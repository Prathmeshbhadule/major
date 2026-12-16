"""
ForestWatch AI - Satellite Data Acquisition Page
Supports local image upload (PNG, JPG, GeoTIFF), bundled sample catalog loading,
Pan-India Google Earth Engine Sentinel-2 fetching, and server-side state screening.
"""

import os
import datetime
import json
import streamlit as st
from PIL import Image
import numpy as np
import geopandas as gpd

from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header, is_dark_theme
from modules.satellite_data import (
    get_image_file_summary,
    check_gee_status,
    list_sample_datasets
)
from modules.image_processing import load_image_as_array, normalize_to_uint8
from modules.india_regions import (
    INDIA_FOREST_REGIONS,
    INDIA_STATES_BBOX,
    recommend_scale_for_bbox,
    get_recommended_crs_for_bbox,
    get_realtime_comparison_windows
)
from src.gee_client import GEEClient

st.set_page_config(
    page_title="Satellite Data | ForestWatch AI",
    page_icon="🛰️",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("Satellite Data Acquisition", "Module 1: Pan-India Sentinel-2 Ingestion, Validation & Server-Side Screening")

tab_upload, tab_samples, tab_gee, tab_india_scan = st.tabs([
    "📤 Upload Local Imagery",
    "📦 Bundled Demonstration Datasets",
    "🛰️ Live Sentinel-2 Acquisition (Any India AOI)",
    "🇮🇳 Pan-India State Screening (GEE)"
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

        dark = is_dark_theme()
        title_col = "#e5eef5" if dark else "#111111"
        body_col = "#8b97a6" if dark else "#374151"
        dim_col = "#5c6877" if dark else "#6b7280"
        st.markdown(f"""
        <div class="gl-panel">
            <div class="gl-panel-label">Reference Dataset</div>
            <h4 style="margin: 0 0 8px 0; color: {title_col};">{selected_dataset['name']}</h4>
            <p style="margin: 4px 0; color: {body_col}; font-size: 13.5px;"><b style="color:{title_col};">Region:</b> {selected_dataset['region']}</p>
            <p style="margin: 4px 0; color: {body_col}; font-size: 13.5px;"><b style="color:{title_col};">Format:</b> {selected_dataset['format']} &nbsp;|&nbsp; <b style="color:{title_col};">Resolution:</b> {selected_dataset['resolution']}</p>
            <p style="margin: 4px 0; color: {body_col}; font-size: 13.5px;"><b style="color:{title_col};">CRS:</b> {selected_dataset['crs']} &nbsp;|&nbsp; <b style="color:{title_col};">Georeferenced:</b> {'Yes' if selected_dataset['is_georeferenced'] else 'No (Pixel Coordinates)'}</p>
            <p style="margin: 6px 0 0 0; font-size: 13px; color: {dim_col};"><i>{selected_dataset['description']}</i></p>
        </div>
        """, unsafe_allow_html=True)

        col_s1, col_s2 = st.columns(2)
        early_path = os.path.join("data/samples", selected_dataset["earlier_file"])
        late_path = os.path.join("data/samples", selected_dataset["later_file"])

        with col_s1:
            st.markdown(f"**Baseline Image ({selected_dataset['date_earlier']})**")
            arr_e, meta_e = load_image_as_array(early_path)
            if arr_e is not None:
                rgb_e = arr_e[:, :, :3].astype(np.uint8) if arr_e.shape[2] >= 3 else arr_e[:, :, 0].astype(np.uint8)
                st.image(rgb_e, caption=f"Baseline: {selected_dataset['date_earlier']}", use_container_width=True)

        with col_s2:
            st.markdown(f"**Target Image ({selected_dataset['date_later']})**")
            arr_l, meta_l = load_image_as_array(late_path)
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
                "meta_early": meta_e,
                "meta_late": meta_l,
                "sample_info": selected_dataset
            }
            st.success(f"Loaded '{selected_dataset['name']}'! Navigating to Change Detection...")
            st.switch_page("pages/3_Change_Detection.py")
    else:
        st.warning("No demonstration datasets found in `data/samples/`. Run sample generator or load images.")


# ==========================================
# TAB 3: LIVE SENTINEL-2 (ANY INDIA REGION)
# ==========================================
with tab_gee:
    st.markdown("### 🛰️ Sentinel-2 Surface Reflectance via Google Earth Engine (Pan-India)")
    st.markdown("""
    Fetch real **Sentinel-2 MSI Level-2A (`COPERNICUS/S2_SR_HARMONIZED`)** cloud-masked 4-band composites
    (`Red`, `Green`, `Blue`, `NIR`) for **any forest region across India**.
    """)

    is_gee_ready, gee_msg, _ = check_gee_status()
    if is_gee_ready:
        st.success(f"🟢 {gee_msg}")
    else:
        st.warning(f"🟡 {gee_msg}")

    aoi_mode = st.radio(
        "Area of Interest (AOI) Selection Mode",
        ["India Forest Reserve Presets", "Custom Bounding Box (Any Coordinates in India)", "Upload Custom AOI GeoJSON"],
        horizontal=True
    )

    selected_bbox = [77.15, 21.40, 77.25, 21.50]
    selected_label = "Melghat Tiger Reserve, Maharashtra"

    if aoi_mode == "India Forest Reserve Presets":
        preset_keys = [k for k in INDIA_FOREST_REGIONS.keys() if "All India Overview" not in k]
        selected_label = st.selectbox("Select Forest Region Across India", preset_keys)
        reg_info = INDIA_FOREST_REGIONS[selected_label]
        selected_bbox = reg_info["bbox"]
        st.caption(f"State: **{reg_info['state']}** | Biome: **{reg_info['biome']}** | Metric CRS: **{get_recommended_crs_for_bbox(selected_bbox)}**")

    elif aoi_mode == "Custom Bounding Box (Any Coordinates in India)":
        selected_label = st.text_input("Custom Region Name", value="Custom India Forest AOI")
        c_b1, c_b2, c_b3, c_b4 = st.columns(4)
        with c_b1:
            min_lon = st.number_input("Min Longitude (°E)", min_value=68.0, max_value=97.5, value=76.20, format="%.4f")
        with c_b2:
            min_lat = st.number_input("Min Latitude (°N)", min_value=6.5, max_value=37.5, value=11.62, format="%.4f")
        with c_b3:
            max_lon = st.number_input("Max Longitude (°E)", min_value=68.0, max_value=97.5, value=76.34, format="%.4f")
        with c_b4:
            max_lat = st.number_input("Max Latitude (°N)", min_value=6.5, max_value=37.5, value=11.75, format="%.4f")
        selected_bbox = [float(min_lon), float(min_lat), float(max_lon), float(max_lat)]
        st.caption(f"Dynamic Metric CRS: **{get_recommended_crs_for_bbox(selected_bbox)}** | Auto-scale: **{recommend_scale_for_bbox(selected_bbox)}m/px**")

    else:
        uploaded_aoi = st.file_uploader("Upload Boundary GeoJSON", type=["geojson", "json"], key="aoi_geojson_upload")
        selected_label = st.text_input("Region Name for Uploaded Boundary", value="Uploaded India AOI")
        if uploaded_aoi is not None:
            try:
                aoi_gdf = gpd.read_file(uploaded_aoi)
                bounds = aoi_gdf.to_crs("EPSG:4326").total_bounds
                selected_bbox = [float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3])]
                st.success(f"Parsed GeoJSON bounds: {selected_bbox}")
            except Exception as e:
                st.error(f"Could not read GeoJSON boundary: {str(e)}")

    win_rt = get_realtime_comparison_windows()
    d_p1s = datetime.date.fromisoformat(win_rt["p1_start"])
    d_p1e = datetime.date.fromisoformat(win_rt["p1_end"])
    d_p2s = datetime.date.fromisoformat(win_rt["p2_start"])
    d_p2e = datetime.date.fromisoformat(win_rt["p2_end"])

    c_d1, c_d2, c_d3 = st.columns([2, 2, 1])
    with c_d1:
        st.markdown("**Baseline Period (Prior-Year Same Season)**")
        p1_start = st.date_input("Start Date (T1)", value=d_p1s, key="gee_p1_s")
        p1_end = st.date_input("End Date (T1)", value=d_p1e, key="gee_p1_e")
    with c_d2:
        st.markdown("**Target Period (Latest Real-Time Window)**")
        p2_start = st.date_input("Start Date (T2)", value=d_p2s, key="gee_p2_s")
        p2_end = st.date_input("End Date (T2)", value=d_p2e, key="gee_p2_e")
    with c_d3:
        cloud_thresh = st.slider("Max Cloud (%)", min_value=1, max_value=60, value=20)
        auto_scale = recommend_scale_for_bbox(selected_bbox)
        st.metric("Resolution", f"{auto_scale} m/px", help="Auto-selected to fit GEE single-request download limit")

    if st.button("🛰️ Fetch Live Sentinel-2 Baseline & Target Imagery", type="primary", use_container_width=True):
        if selected_bbox[0] >= selected_bbox[2] or selected_bbox[1] >= selected_bbox[3]:
            st.error("Invalid bounding box: Min Longitude/Latitude must be smaller than Max Longitude/Latitude.")
        else:
            with st.spinner(f"Querying & downloading Sentinel-2 composites for {selected_label}..."):
                gee_client = GEEClient()
                ok1, msg1, d1 = gee_client.get_sentinel2_composite(selected_bbox, str(p1_start), str(p1_end), cloud_thresh)
                ok2, msg2, d2 = gee_client.get_sentinel2_composite(selected_bbox, str(p2_start), str(p2_end), cloud_thresh)

                if not ok1 or not ok2:
                    st.error(f"Composite query failed. Baseline: {msg1} | Target: {msg2}")
                else:
                    tag = f"{selected_bbox[0]:.2f}_{selected_bbox[1]:.2f}_{selected_bbox[2]:.2f}_{selected_bbox[3]:.2f}".replace(".", "p")
                    t1_file = os.path.join("data", "raw", f"live_{tag}_{p1_start}.tif")
                    t2_file = os.path.join("data", "raw", f"live_{tag}_{p2_start}.tif")
                    dl1, dl1_msg, _ = gee_client.download_composite_geotiff(d1["composite_image"], selected_bbox, t1_file, scale=auto_scale)
                    dl2, dl2_msg, _ = gee_client.download_composite_geotiff(d2["composite_image"], selected_bbox, t2_file, scale=auto_scale)

                    if dl1 and dl2:
                        arr_e, meta_e = load_image_as_array(t1_file)
                        arr_l, meta_l = load_image_as_array(t2_file)
                        st.session_state["loaded_early_array"] = arr_e
                        st.session_state["loaded_late_array"] = arr_l
                        st.session_state["current_analysis"] = None
                        st.session_state["active_bbox"] = selected_bbox
                        st.session_state["active_dataset_metadata"] = {
                            "region_name": selected_label,
                            "date_earlier": str(p1_start),
                            "date_later": str(p2_start),
                            "data_source": f"Sentinel-2 MSI Level-2A (Live GEE, {auto_scale}m)",
                            "meta_early": meta_e,
                            "meta_late": meta_l
                        }
                        st.success(
                            f"✅ Downloaded {d1['metadata']['scene_count']} (T1) & {d2['metadata']['scene_count']} (T2) Sentinel-2 scenes! "
                            "Ready in Change Detection."
                        )
                        c_prev1, c_prev2 = st.columns(2)
                        with c_prev1:
                            st.image(normalize_to_uint8(arr_e[:, :, :3]), caption=f"Live Sentinel-2 Baseline ({p1_start} to {p1_end})", use_container_width=True)
                        with c_prev2:
                            st.image(normalize_to_uint8(arr_l[:, :, :3]), caption=f"Live Sentinel-2 Target ({p2_start} to {p2_end})", use_container_width=True)
                        if st.button("➡️ Run Change Detection on This Live Sentinel-2 Pair", type="primary", use_container_width=True, key="go_cd_live"):
                            st.switch_page("pages/3_Change_Detection.py")
                    else:
                        st.error(f"GeoTIFF download failed: {dl1_msg} | {dl2_msg}")


# ==========================================
# TAB 4: PAN-INDIA STATE SCREENING (GEE)
# ==========================================
with tab_india_scan:
    st.markdown("### 🇮🇳 Pan-India Server-Side Forest Disturbance Screening")
    st.markdown("""
    Instead of downloading hundreds of gigabytes of imagery, ForestGuard AI executes **dNDVI + Hansen Forest Mask (`treecover2000 >= 30%`)**
    directly on Google Earth Engine servers across Indian States and returns lightweight summary metrics.
    """)

    available_states = sorted(list(INDIA_STATES_BBOX.keys()))
    default_states = ["Maharashtra", "Madhya Pradesh", "Assam", "Kerala", "Odisha", "Uttarakhand"]
    chosen_states = st.multiselect(
        "Select Indian States to Screen (Select more or all for Pan-India scan)",
        options=available_states,
        default=[s for s in default_states if s in available_states]
    )

    c_sc1, c_sc2, c_sc3 = st.columns(3)
    with c_sc1:
        sc_p1 = st.text_input("Baseline Window (Prior-Year)", value=f"{win_rt['p1_start']} to {win_rt['p1_end']}")
    with c_sc2:
        sc_p2 = st.text_input("Target Window (Real-Time)", value=f"{win_rt['p2_start']} to {win_rt['p2_end']}")
    with c_sc3:
        sc_thresh = st.slider("dNDVI Screening Threshold", 0.10, 0.40, 0.20, 0.05)

    if st.button("🚀 Run Pan-India GEE Server-Side Scan", type="primary", use_container_width=True):
        if not chosen_states:
            st.warning("Select at least one Indian state.")
        else:
            with st.spinner("Running server-side Sentinel-2 + Hansen forest screening inside Google Earth Engine..."):
                try:
                    p1_s, p1_e = [x.strip() for x in sc_p1.split("to")]
                    p2_s, p2_e = [x.strip() for x in sc_p2.split("to")]
                    gee_client = GEEClient()
                    ok_scan, scan_msg, df_scan = gee_client.scan_india_states_gee(
                        p1_start=p1_s, p1_end=p1_e, p2_start=p2_s, p2_end=p2_e,
                        ndvi_drop_threshold=sc_thresh,
                        state_names=chosen_states
                    )
                    if ok_scan and not df_scan.empty:
                        st.success(scan_msg)
                        st.dataframe(df_scan, use_container_width=True, hide_index=True)
                        st.download_button(
                            "📥 Export State Screening Summary (CSV)",
                            data=df_scan.to_csv(index=False),
                            file_name="india_state_screening.csv",
                            mime="text/csv"
                        )
                    else:
                        st.error(scan_msg)
                except Exception as e:
                    st.error(f"Invalid date window or screening error: {str(e)}")
