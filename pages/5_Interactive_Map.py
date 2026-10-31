"""
ForestGuard AI - Interactive Geospatial Monitoring Map
Module 4: Multi-Layer Folium GIS Visualization with Study-Area Extent,
Protected-Area Sanctuaries, Candidate Disturbance Polygons, and High-Priority Risk Zones.
"""

import os
import json
import streamlit as st
import folium
from folium import plugins
from streamlit_folium import st_folium
import geopandas as gpd

from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header
from modules.alert_generation import list_alerts
from modules.map_visualization import DEMO_REGIONS, get_severity_color

st.set_page_config(
    page_title="Interactive Map | ForestGuard AI",
    page_icon="🗺️",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("Interactive Forest Geospatial Map", "Module 4: Study Area Boundaries, Protected Sanctuaries & AI Risk Heatmaps")

# Control Bar
c_ctrl1, c_ctrl2, c_ctrl3, c_ctrl4 = st.columns([2, 1, 1, 1])

with c_ctrl1:
    region_choice = st.selectbox(
        "Study Area Selection",
        list(DEMO_REGIONS.keys()),
        help="Select a monitored forest reserve in Maharashtra, India."
    )
reg_data = DEMO_REGIONS[region_choice]

with c_ctrl2:
    st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
    show_disturbances = st.checkbox("Disturbance Polygons", value=True)
    st.markdown("</div>", unsafe_allow_html=True)

with c_ctrl3:
    st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
    show_pa_boundaries = st.checkbox("Protected Sanctuaries", value=True)
    st.markdown("</div>", unsafe_allow_html=True)

with c_ctrl4:
    st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
    show_risk_heat = st.checkbox("High-Priority Zones", value=True)
    st.markdown("</div>", unsafe_allow_html=True)

# Build Folium Map
m = folium.Map(
    location=[reg_data["lat"], reg_data["lon"]],
    zoom_start=reg_data["zoom"],
    tiles=None
)

# 1. Base Tile Layers
folium.TileLayer(
    tiles="OpenStreetMap",
    name="Street Map (OpenStreetMap)",
    overlay=False,
    control=True
).add_to(m)

folium.TileLayer(
    tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    attr="Esri World Imagery",
    name="Satellite Imagery (Esri)",
    overlay=False,
    control=True
).add_to(m)

folium.TileLayer(
    tiles="CartoDB positron",
    name="Light Minimal (CartoDB)",
    overlay=False,
    control=True
).add_to(m)

# 2. AOI Bounding Box
aoi_rect = folium.Rectangle(
    bounds=reg_data["bounds"],
    color="#1b5e20",
    weight=2,
    dash_array="6",
    fill=False,
    popup=f"<b>AOI Perimeter</b><br>{region_choice}",
    tooltip="Configured Study Area Boundary"
)
aoi_rect.add_to(m)

# 3. Protected-Area Boundaries Layer
pa_geojson_path = "data/reference/protected_areas.geojson"
if show_pa_boundaries and os.path.exists(pa_geojson_path):
    try:
        pa_gdf = gpd.read_file(pa_geojson_path)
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
                    "fillOpacity": 0.18
                },
                popup=folium.Popup(f"<b>{row['name']}</b><br>Designation: {row.get('designation')}<br>Status: {row.get('legal_status')}", max_width=300),
                tooltip=f"Protected Sanctuary: {row['name']}"
            ).add_to(pa_group)
        pa_group.add_to(m)
    except Exception as e:
        st.warning(f"Could not render protected area layer: {str(e)}")

# 4. Candidate Disturbance Polygons Layer
dist_geojson_path = "outputs/tables/candidate_disturbances.geojson"
if show_disturbances and os.path.exists(dist_geojson_path):
    try:
        dist_gdf = gpd.read_file(dist_geojson_path)
        if not dist_gdf.empty:
            dist_group = folium.FeatureGroup(name="Candidate Disturbances (NDVI)", show=True)
            for _, row in dist_gdf.iterrows():
                area_text = f"{row.get('area_ha', 0):.2f} ha"
                folium.GeoJson(
                    row["geometry"],
                    style_function=lambda x: {
                        "color": "#b91c1c",
                        "weight": 2.0,
                        "fillColor": "#ef4444",
                        "fillOpacity": 0.55
                    },
                    popup=folium.Popup(f"<b>Disturbance Polygon: {row.get('region_id')}</b><br>Area: {area_text}<br>Status: {row.get('protected_area_intersection', 'Unverified')}", max_width=300),
                    tooltip=f"Potential Disturbance ({area_text})"
                ).add_to(dist_group)
            dist_group.add_to(m)
    except Exception as e:
        st.warning(f"Could not render disturbance polygons: {str(e)}")

# 5. High-Priority Risk Zones Layer
prio_geojson_path = "outputs/tables/prevention_priorities.geojson"
if show_risk_heat and os.path.exists(prio_geojson_path):
    try:
        prio_gdf = gpd.read_file(prio_geojson_path)
        if not prio_gdf.empty:
            # Show top 25 high priority zones
            top_prio = prio_gdf[prio_gdf["priority_category"] == "HIGH_PRIORITY"].head(25)
            prio_group = folium.FeatureGroup(name="Priority Inspection Zones (MCDA)", show=True)
            for _, row in top_prio.iterrows():
                folium.CircleMarker(
                    location=[row["centroid_lat"], row["centroid_lon"]],
                    radius=8,
                    color="#991b1b",
                    fill=True,
                    fill_color="#dc2626",
                    fill_opacity=0.75,
                    popup=folium.Popup(f"<b>Priority Cell: {row['zone_id']} (Rank #{row.get('rank', 1)})</b><br>Priority Score: {row.get('priority_score', 0):.3f}<br>Predicted Risk: {row.get('predicted_risk_score', 0):.2f}<br>Action: {row.get('recommended_action')}", max_width=300),
                    tooltip=f"Inspection Priority #{row.get('rank')}"
                ).add_to(prio_group)
            prio_group.add_to(m)
    except Exception as e:
        st.warning(f"Could not render priority zones: {str(e)}")

# 6. Map Legend
legend_html = """
<div style="
    position: fixed;
    bottom: 25px;
    right: 25px;
    z-index: 1000;
    background-color: white;
    padding: 10px 14px;
    border-radius: 6px;
    box-shadow: 0 2px 6px rgba(0,0,0,0.3);
    font-family: Arial, sans-serif;
    font-size: 12px;
    line-height: 18px;
">
    <b>Geospatial Layer Legend</b><br>
    <span style="color:#ef4444;">&#9632;</span> Candidate Disturbance Polygon<br>
    <span style="color:#22c55e;">&#9632;</span> Protected Sanctuary Core Habitat<br>
    <span style="color:#38bdf8;">&#9632;</span> Eco-Sensitive Buffer Perimeter<br>
    <i class="fa fa-circle" style="color:#dc2626"></i> High-Priority Inspection Cell<br>
    <span style="color:#1b5e20;">&#9633;</span> Configured AOI Boundary
</div>
"""
m.get_root().html.add_child(folium.Element(legend_html))
folium.LayerControl(collapsed=False).add_to(m)

# Render Map
st_folium(m, width="100%", height=560, returned_objects=[])

st.markdown(f"""
<div class="disclaimer-box">
    <b>📍 Study Area:</b> {region_choice} ({reg_data['state']})<br>
    <b>Scientific Integrity Protocol:</b> Disturbance polygons represent bi-temporal vegetation drop derived from Sentinel-2 surface reflectance.
    Overlap with protected-area boundaries serves as an administrative screening indicator, not an automatic criminal determination.
</div>
""", unsafe_allow_html=True)
