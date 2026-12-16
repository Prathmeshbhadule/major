"""
ForestGuard AI - Interactive Geospatial Monitoring Map
Module 4: Multi-Layer Folium GIS Visualization with Complete Pan-India Coverage,
Live Google Earth Engine Sentinel-2 Satellite Tiles for Every Region,
Live WDPA Protected Areas, Candidate Disturbance Polygons, and Priority Risk Zones.
"""

import os
import json
import pandas as pd
import streamlit as st
import folium
from streamlit_folium import st_folium
import geopandas as gpd
from shapely.geometry import Polygon, MultiPolygon
from shapely.ops import unary_union

from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header
from modules.india_regions import INDIA_FOREST_REGIONS, INDIA_BOUNDS, recommend_scale_for_bbox, get_realtime_comparison_windows
from modules.image_processing import load_image_as_array
from src.gee_client import GEEClient


def _to_polygonal_geom(geom):
    """Unpacks GeometryCollections into Polygon/MultiPolygon so Folium get_bounds() never fails."""
    if geom is None or geom.is_empty:
        return None
    if isinstance(geom, (Polygon, MultiPolygon)):
        return geom
    polys = [g for g in getattr(geom, "geoms", []) if isinstance(g, (Polygon, MultiPolygon)) and not g.is_empty]
    if not polys:
        return None
    return unary_union(polys)


@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_cached_region_s2_tiles(bbox_tuple):
    """Caches live Sentinel-2 XYZ tile URLs from GEE for a specific Indian region."""
    gee = GEEClient()
    if not gee.is_authenticated:
        return False, gee.auth_message, {}
    return gee.get_sentinel2_tile_layers_gee(list(bbox_tuple))


@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_cached_region_wdpa(bbox_tuple):
    """Caches live WDPA Protected Area GeoJSON string from GEE for a specific region."""
    gee = GEEClient()
    if not gee.is_authenticated:
        return False, "GEE not authenticated", None
    ok, msg, gdf = gee.fetch_wdpa_protected_areas_gee(list(bbox_tuple))
    if ok and gdf is not None and not gdf.empty:
        gdf["geometry"] = gdf["geometry"].apply(_to_polygonal_geom)
        gdf = gdf[gdf["geometry"].notnull() & ~gdf["geometry"].is_empty]
        if not gdf.empty:
            return True, msg, gdf.to_json()
    return ok, msg, None


@st.cache_data(ttl=1800, show_spinner=False)
def _fetch_cached_india_overview_tiles():
    """Caches Pan-India Hansen Forest Cover, Recent Loss, and All-India WDPA tile URLs."""
    gee = GEEClient()
    if not gee.is_authenticated:
        return False, gee.auth_message, {}
    return gee.get_india_forest_overview_tiles_gee()


st.set_page_config(
    page_title="Interactive Map | ForestGuard AI",
    page_icon="🗺️",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("Interactive Forest Geospatial Map", "Module 4: Live Pan-India Sentinel-2 Imagery, Protected Sanctuaries & AI Risk Heatmaps")

# Control Bar
c_ctrl1, c_ctrl2, c_ctrl3, c_ctrl4 = st.columns([2, 1, 1, 1])

with c_ctrl1:
    region_choice = st.selectbox(
        "Study Area Selection (Pan-India)",
        list(INDIA_FOREST_REGIONS.keys()),
        help="Select All-India national scale or any monitored forest biome across India."
    )
reg_data = INDIA_FOREST_REGIONS[region_choice]
is_all_india = "All India Overview" in region_choice

with c_ctrl2:
    st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
    show_live_s2 = st.checkbox("Live GEE Satellite", value=True)
    st.markdown("</div>", unsafe_allow_html=True)

with c_ctrl3:
    st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
    show_pa_boundaries = st.checkbox("Protected Sanctuaries", value=True)
    st.markdown("</div>", unsafe_allow_html=True)

with c_ctrl4:
    st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
    show_disturbances = st.checkbox("Disturbance & Risk", value=True)
    st.markdown("</div>", unsafe_allow_html=True)

# Fetch live GEE tile layers for the selected region
live_tiles_info = {}
live_wdpa_geojson = None

if show_live_s2:
    if is_all_india:
        with st.spinner("Loading Pan-India Hansen Forest Cover & WDPA Protected Area tiles from Google Earth Engine..."):
            ok_ov, msg_ov, ov_data = _fetch_cached_india_overview_tiles()
            if ok_ov:
                live_tiles_info = ov_data.get("tile_urls", {})
                st.caption(f"🛰️ **Live GEE National Stream:** {msg_ov}")
            else:
                st.caption(f"ℹ️ {msg_ov}")
    else:
        with st.spinner(f"Streaming live Sentinel-2 satellite imagery & WDPA boundaries for {region_choice}..."):
            bbox_tuple = tuple(reg_data["bbox"])
            ok_s2, msg_s2, s2_data = _fetch_cached_region_s2_tiles(bbox_tuple)
            if ok_s2:
                live_tiles_info = s2_data.get("tile_urls", {})
                st.caption(f"🛰️ **Live GEE Sentinel-2 Stream:** {msg_s2}")
            else:
                st.caption(f"ℹ️ Sentinel-2 stream note: {msg_s2}")

            if show_pa_boundaries:
                ok_pa, msg_pa, pa_json_str = _fetch_cached_region_wdpa(bbox_tuple)
                if ok_pa and pa_json_str:
                    live_wdpa_geojson = pa_json_str

# Quick button to pull real Sentinel-2 GeoTIFFs for this region straight into Change Detection
if not is_all_india:
    if st.button(f"⚡ Fetch Real Sentinel-2 GeoTIFFs & Run Change Detection for {region_choice}", use_container_width=True):
        with st.spinner(f"Downloading 4-band Sentinel-2 GeoTIFFs for {region_choice}..."):
            gee_dl = GEEClient()
            bbox = reg_data["bbox"]
            auto_scale = recommend_scale_for_bbox(bbox)
            win = get_realtime_comparison_windows()
            ok1, m1, d1 = gee_dl.get_sentinel2_composite(bbox, win["p1_start"], win["p1_end"], 25.0)
            ok2, m2, d2 = gee_dl.get_sentinel2_composite(bbox, win["p2_start"], win["p2_end"], 25.0)
            if ok1 and ok2:
                tag = f"{bbox[0]:.2f}_{bbox[1]:.2f}_{bbox[2]:.2f}_{bbox[3]:.2f}".replace(".", "p")
                t1_file = os.path.join("data", "raw", f"live_{tag}_{win['p1_start']}.tif")
                t2_file = os.path.join("data", "raw", f"live_{tag}_{win['p2_start']}.tif")
                dl1, dl1_msg, _ = gee_dl.download_composite_geotiff(d1["composite_image"], bbox, t1_file, scale=auto_scale)
                dl2, dl2_msg, _ = gee_dl.download_composite_geotiff(d2["composite_image"], bbox, t2_file, scale=auto_scale)
                if dl1 and dl2:
                    arr_e, meta_e = load_image_as_array(t1_file)
                    arr_l, meta_l = load_image_as_array(t2_file)
                    st.session_state["loaded_early_array"] = arr_e
                    st.session_state["loaded_late_array"] = arr_l
                    st.session_state["current_analysis"] = None
                    st.session_state["active_dataset_metadata"] = {
                        "region_name": region_choice,
                        "date_earlier": win["p1_start"],
                        "date_later": win["p2_end"],
                        "data_source": f"Sentinel-2 MSI Level-2A (Live GEE, {auto_scale}m)",
                        "meta_early": meta_e,
                        "meta_late": meta_l
                    }
                    st.switch_page("pages/3_Change_Detection.py")
                else:
                    st.error(f"GeoTIFF download failed: {dl1_msg} | {dl2_msg}")
            else:
                st.error(f"GEE composite query failed: {m1} | {m2}")

# Build Folium Map
m = folium.Map(
    location=[reg_data["lat"], reg_data["lon"]],
    zoom_start=reg_data["zoom"],
    tiles=None
)

if is_all_india:
    m.fit_bounds(INDIA_BOUNDS)

# 1. Base Tile Layers (100% keyless providers — no API key required)
folium.TileLayer(
    tiles="OpenStreetMap",
    name="Street Map (OpenStreetMap)",
    overlay=False,
    control=True
).add_to(m)

folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    attr="Esri, HERE, Garmin, © OpenStreetMap contributors",
    name="Dark Minimal (Esri Canvas)",
    overlay=False,
    control=True
).add_to(m)

folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Esri World Imagery",
    name="Satellite Imagery (Esri Base)",
    overlay=False,
    control=True
).add_to(m)

# 2. Live GEE Satellite Image Overlays (Pan-India OR Selected Reserve)
if show_live_s2 and live_tiles_info:
    if is_all_india:
        if "hansen_treecover" in live_tiles_info:
            folium.TileLayer(
                tiles=live_tiles_info["hansen_treecover"],
                attr="Hansen/UMD/Google/USGS/NASA",
                name="Pan-India Forest Cover (Hansen)",
                overlay=True,
                control=True,
                show=True
            ).add_to(m)
        if "hansen_recent_loss" in live_tiles_info:
            folium.TileLayer(
                tiles=live_tiles_info["hansen_recent_loss"],
                attr="Hansen/UMD/Google/USGS/NASA",
                name="Pan-India Historical Forest Loss",
                overlay=True,
                control=True,
                show=True
            ).add_to(m)
        if "wdpa_india" in live_tiles_info and show_pa_boundaries:
            folium.TileLayer(
                tiles=live_tiles_info["wdpa_india"],
                attr="UNEP-WCMC WDPA India",
                name="All-India Protected Areas (WDPA)",
                overlay=True,
                control=True,
                show=True
            ).add_to(m)
    else:
        if "rgb_t1" in live_tiles_info:
            folium.TileLayer(
                tiles=live_tiles_info["rgb_t1"],
                attr="Copernicus Sentinel-2 / GEE",
                name="Sentinel-2 Prior-Year Baseline RGB",
                overlay=True,
                control=True,
                show=False
            ).add_to(m)
        if "rgb_t2" in live_tiles_info:
            folium.TileLayer(
                tiles=live_tiles_info["rgb_t2"],
                attr="Copernicus Sentinel-2 / GEE",
                name="Sentinel-2 Real-Time Target RGB",
                overlay=True,
                control=True,
                show=True
            ).add_to(m)
        if "ndvi_t2" in live_tiles_info:
            folium.TileLayer(
                tiles=live_tiles_info["ndvi_t2"],
                attr="Copernicus Sentinel-2 / GEE",
                name="Sentinel-2 Live NDVI",
                overlay=True,
                control=True,
                show=False
            ).add_to(m)
        if "dndvi_loss" in live_tiles_info:
            folium.TileLayer(
                tiles=live_tiles_info["dndvi_loss"],
                attr="Copernicus Sentinel-2 / GEE",
                name="Sentinel-2 Canopy Drop (dNDVI >= 0.20)",
                overlay=True,
                control=True,
                show=True
            ).add_to(m)

# 3. India State & UT Boundary Coverage Layer
india_states_path = "data/reference/india_states.geojson"
if os.path.exists(india_states_path):
    try:
        states_gdf = gpd.read_file(india_states_path)
        states_gdf["geometry"] = states_gdf["geometry"].apply(_to_polygonal_geom)
        states_gdf = states_gdf[states_gdf["geometry"].notnull() & ~states_gdf["geometry"].is_empty]
        india_states_geojson = json.loads(states_gdf.to_json())
        states_group = folium.FeatureGroup(
            name="India State / UT Coverage",
            show=is_all_india
        )
        folium.GeoJson(
            india_states_geojson,
            style_function=lambda x: {
                "color": "#16a34a",
                "weight": 1.2,
                "fillColor": "#4ade80",
                "fillOpacity": 0.04
            },
            highlight_function=lambda x: {
                "color": "#15803d",
                "weight": 2.5,
                "fillOpacity": 0.14
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["ADM1_NAME"],
                aliases=["State / UT:"],
                sticky=True
            )
        ).add_to(states_group)
        states_group.add_to(m)
    except Exception as e:
        st.warning(f"Could not render India state boundaries: {str(e)}")

# 4. AOI Bounding Box / Pan-India Monitoring Stations
if is_all_india:
    stations_group = folium.FeatureGroup(name="India Forest Monitoring Regions", show=True)
    for r_name, r_info in INDIA_FOREST_REGIONS.items():
        if "All India Overview" in r_name:
            continue
        popup_html = (
            f"<div style='color:#111827; font-family:Arial,sans-serif; font-size:12px;'>"
            f"<b style='color:#166534;'>{r_name}</b><br>"
            f"<b>State:</b> {r_info['state']}<br>"
            f"<b>Biome:</b> {r_info['biome']}<br>"
            f"<small>{r_info['description']}</small></div>"
        )
        folium.Marker(
            location=[r_info["lat"], r_info["lon"]],
            popup=folium.Popup(popup_html, max_width=280),
            tooltip=f"{r_name} ({r_info['state']})",
            icon=folium.Icon(color="green", icon="tree", prefix="fa")
        ).add_to(stations_group)
    stations_group.add_to(m)
else:
    folium.Rectangle(
        bounds=reg_data["bounds"],
        color="#1b5e20",
        weight=2,
        dash_array="6",
        fill=False,
        popup=f"<div style='color:#111827;'><b>AOI Perimeter</b><br>{region_choice}</div>",
        tooltip="Configured Study Area Boundary"
    ).add_to(m)

# 5. Protected-Area Boundaries Layer (Live GEE WDPA for selected reserve, or cached local file)
if show_pa_boundaries and not is_all_india:
    pa_gdf = None
    if live_wdpa_geojson:
        try:
            pa_gdf = gpd.read_file(live_wdpa_geojson)
        except Exception:
            pa_gdf = None
    if pa_gdf is None and os.path.exists("data/reference/protected_areas.geojson"):
        try:
            pa_gdf = gpd.read_file("data/reference/protected_areas.geojson")
        except Exception:
            pa_gdf = None

    if pa_gdf is not None and not pa_gdf.empty:
        pa_gdf["geometry"] = pa_gdf["geometry"].apply(_to_polygonal_geom)
        pa_gdf = pa_gdf[pa_gdf["geometry"].notnull() & ~pa_gdf["geometry"].is_empty]
        if not pa_gdf.empty:
            pa_group = folium.FeatureGroup(name="Protected Areas (WDPA)", show=True)
            for _, row in pa_gdf.iterrows():
                is_core = row.get("is_core", False)
                color = "#15803d" if is_core else "#0284c7"
                fill_color = "#22c55e" if is_core else "#38bdf8"
                folium.GeoJson(
                    row["geometry"],
                    style_function=lambda x, c=color, fc=fill_color: {
                        "color": c,
                        "weight": 2.5,
                        "fillColor": fc,
                        "fillOpacity": 0.14
                    },
                    popup=folium.Popup(
                        f"<div style='color:#111827;'><b>{row.get('name', 'Protected Area')}</b><br>Designation: {row.get('designation', 'N/A')}<br>Status: {row.get('legal_status', 'WDPA')}</div>",
                        max_width=300
                    ),
                    tooltip=f"Protected Sanctuary: {row.get('name', 'Protected Area')}"
                ).add_to(pa_group)
            pa_group.add_to(m)

# 6. Candidate Disturbance Polygons & Priority Zones (when computed locally)
dist_geojson_path = "outputs/tables/candidate_disturbances.geojson"
if show_disturbances and os.path.exists(dist_geojson_path):
    try:
        dist_gdf = gpd.read_file(dist_geojson_path)
        dist_gdf["geometry"] = dist_gdf["geometry"].apply(_to_polygonal_geom)
        dist_gdf = dist_gdf[dist_gdf["geometry"].notnull() & ~dist_gdf["geometry"].is_empty]
        if not dist_gdf.empty:
            dist_group = folium.FeatureGroup(name="Candidate Disturbances (Vector)", show=True)
            for _, row in dist_gdf.iterrows():
                area_text = f"{row.get('area_ha', 0):.2f} ha"
                leg_score = row.get("illegality_suspicion_score")
                leg_score_str = f"{float(leg_score):.2f} / 1.00" if pd.notnull(leg_score) else "N/A"
                leg_status = row.get("legality_screening_status", "UNSCREENED")
                rect_score = row.get("rectangularity_score")
                rect_str = f"{float(rect_score):.2f}" if pd.notnull(rect_score) else "N/A"
                fire_val = row.get("fire_hotspot_detected")
                fire_str = str(fire_val) if pd.notnull(fire_val) and str(fire_val).strip() else "Not queried"
                folium.GeoJson(
                    row["geometry"],
                    style_function=lambda x, ls=leg_status: {
                        "color": "#991b1b" if ls == "HIGH_ILLEGALITY_SUSPICION" else ("#b45309" if ls == "MODERATE_SUSPICION_PERMIT_CHECK" else "#047857"),
                        "weight": 2.0,
                        "fillColor": "#ef4444" if ls == "HIGH_ILLEGALITY_SUSPICION" else ("#f59e0b" if ls == "MODERATE_SUSPICION_PERMIT_CHECK" else "#10b981"),
                        "fillOpacity": 0.55
                    },
                    popup=folium.Popup(
                        f"<div style='color:#111827; font-family:Arial,sans-serif; font-size:12px;'>"
                        f"<b>Disturbance Polygon: {row.get('region_id')}</b><br>"
                        f"<b>Area:</b> {area_text}<br>"
                        f"<b>PA Status:</b> {row.get('protected_area_intersection', 'Unverified')}<br>"
                        f"<b>Legality Screening:</b> <code>{leg_status}</code><br>"
                        f"<b>Illegality Score:</b> {leg_score_str}<br>"
                        f"<b>Rectangularity:</b> {rect_str} | <b>FIRMS Fire:</b> {fire_str}</div>",
                        max_width=320
                    ),
                    tooltip=f"Potential Disturbance ({area_text} | {leg_status})"
                ).add_to(dist_group)
            dist_group.add_to(m)
    except Exception:
        pass

prio_geojson_path = "outputs/tables/prevention_priorities.geojson"
if show_disturbances and os.path.exists(prio_geojson_path):
    try:
        prio_gdf = gpd.read_file(prio_geojson_path)
        if not prio_gdf.empty:
            top_prio = prio_gdf[prio_gdf["priority_category"] == "HIGH_PRIORITY"].head(25)
            if not top_prio.empty:
                prio_group = folium.FeatureGroup(name="Priority Inspection Zones (MCDA)", show=True)
                for _, row in top_prio.iterrows():
                    folium.CircleMarker(
                        location=[row["centroid_lat"], row["centroid_lon"]],
                        radius=8,
                        color="#991b1b",
                        fill=True,
                        fill_color="#dc2626",
                        fill_opacity=0.75,
                        popup=folium.Popup(
                            f"<div style='color:#111827;'><b>Priority Cell: {row['zone_id']} (Rank #{row.get('rank', 1)})</b><br>Priority Score: {row.get('priority_score', 0):.3f}<br>Predicted Risk: {row.get('predicted_risk_score', 0):.2f}<br>Action: {row.get('recommended_action')}</div>",
                            max_width=300
                        ),
                        tooltip=f"Inspection Priority #{row.get('rank')}"
                    ).add_to(prio_group)
                prio_group.add_to(m)
    except Exception:
        pass

# 7. Map Legend (explicit high-contrast dark text on white card)
legend_html = """
<div style="
    position: fixed;
    bottom: 25px;
    right: 25px;
    z-index: 1000;
    background-color: #ffffff;
    color: #111827 !important;
    border: 1px solid #cbd5e1;
    padding: 10px 14px;
    border-radius: 6px;
    box-shadow: 0 2px 6px rgba(0,0,0,0.35);
    font-family: Arial, sans-serif;
    font-size: 12px;
    line-height: 20px;
">
    <div style="font-weight: 700; color: #111827; margin-bottom: 4px;">Geospatial Layer Legend</div>
    <div><span style="color:#ef4444;">&#9632;</span> <span style="color:#111827;">Canopy Drop / Forest Loss</span></div>
    <div><span style="color:#22c55e;">&#9632;</span> <span style="color:#111827;">Protected Sanctuary / Forest Cover</span></div>
    <div><span style="color:#0ea5e9;">&#9632;</span> <span style="color:#111827;">WDPA Protected Area Perimeter</span></div>
    <div><i class="fa fa-circle" style="color:#dc2626;"></i> <span style="color:#111827;">High-Priority Inspection Cell</span></div>
    <div><span style="color:#16a34a;">&#9633;</span> <span style="color:#111827;">India State / AOI Boundary</span></div>
</div>
"""
m.get_root().html.add_child(folium.Element(legend_html))
folium.LayerControl(collapsed=False).add_to(m)

st_folium(m, width="100%", height=580, returned_objects=[])

st.markdown(f"""
<div class="disclaimer-box">
    <b>📍 Study Area:</b> {region_choice} ({reg_data['state']} — {reg_data['biome']})<br>
    <b>Description:</b> {reg_data['description']}<br>
    <b>Scientific Integrity Protocol:</b> Sentinel-2 imagery and NDVI drop overlays represent biophysical canopy changes streamed from Google Earth Engine.
    Overlap with protected-area boundaries serves as an administrative screening indicator, not an automatic criminal determination.
</div>
""", unsafe_allow_html=True)
