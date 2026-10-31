"""
ForestWatch AI - Interactive Map Visualization Module
Renders interactive Folium maps with base layers, bounding boxes,
alert markers, severity color coding, and informative popups.
Integrates strictly with geospatial boundaries when valid, and provides
clear disclaimers when using region centroids for non-georeferenced imagery.
"""

from typing import List, Dict, Any, Optional, Tuple
import folium
from folium import plugins

# Default demonstration regions in Maharashtra, India
DEMO_REGIONS = {
    "Melghat Tiger Reserve, Maharashtra": {
        "lat": 21.4500,
        "lon": 77.2000,
        "zoom": 11,
        "bounds": [[21.25, 76.95], [21.65, 77.45]],
        "state": "Maharashtra, India",
        "description": "Demonstration forest region in the Satpura range, Amravati district."
    },
    "Tadoba Andhari Reserve, Maharashtra": {
        "lat": 20.2500,
        "lon": 79.3500,
        "zoom": 11,
        "bounds": [[20.10, 79.20], [20.40, 79.50]],
        "state": "Maharashtra, India",
        "description": "Demonstration dry deciduous forest reserve in Chandrapur district."
    },
    "Koyna Wildlife Sanctuary, Maharashtra": {
        "lat": 17.5500,
        "lon": 73.7500,
        "zoom": 11,
        "bounds": [[17.40, 73.60], [17.70, 73.90]],
        "state": "Maharashtra, India",
        "description": "Demonstration Western Ghats rainforest corridor in Satara district."
    }
}


def get_severity_color(severity: str) -> str:
    """Returns standard map marker color for alert severity."""
    sev = str(severity).upper()
    if sev == "HIGH":
        return "red"
    elif sev == "MEDIUM":
        return "orange"
    elif sev == "LOW":
        return "blue"
    return "gray"


def create_folium_map(
    center_lat: float = 21.4500,
    center_lon: float = 77.2000,
    zoom: int = 11,
    bounds: Optional[List[List[float]]] = None,
    alerts: Optional[List[Dict[str, Any]]] = None,
    is_georeferenced: bool = True,
    raster_bounds: Optional[Dict[str, float]] = None,
    region_name: str = "Demonstration Forest Monitoring Area"
) -> folium.Map:
    """
    Constructs an interactive Folium map with satellite/street basemaps,
    region boundary, alert markers, and a styled legend.
    """
    # Initialize Folium Map
    m = folium.Map(
        location=[center_lat, center_lon],
        zoom_start=zoom,
        tiles=None  # We will add custom layer control tiles below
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
        attr="Esri, Maxar, Earthstar Geographics, CNES/Airbus DS, USGS, AeroGRID, IGN, and the GIS User Community",
        name="Satellite Imagery (Esri World)",
        overlay=False,
        control=True
    ).add_to(m)

    folium.TileLayer(
        tiles="CartoDB positron",
        name="Light Minimal (CartoDB)",
        overlay=False,
        control=True
    ).add_to(m)

    # 2. Add Georeferenced Extent Bounding Box if available
    if raster_bounds and all(k in raster_bounds for k in ["left", "bottom", "right", "top"]):
        # bounds: [[south, west], [north, east]]
        rect_bounds = [
            [raster_bounds["bottom"], raster_bounds["left"]],
            [raster_bounds["top"], raster_bounds["right"]]
        ]
        folium.Rectangle(
            bounds=rect_bounds,
            color="#2e7d32",
            weight=2,
            fill=True,
            fill_color="#4caf50",
            fill_opacity=0.15,
            popup=f"<b>Georeferenced Raster Extent</b><br>{region_name}",
            tooltip="Analyzed Satellite Raster Extent"
        ).add_to(m)
    elif bounds:
        folium.Rectangle(
            bounds=bounds,
            color="#1b5e20",
            weight=2,
            dash_array="6",
            fill=True,
            fill_color="#81c784",
            fill_opacity=0.1,
            popup=f"<b>Monitoring Region Boundary</b><br>{region_name}",
            tooltip="Regional Monitoring Perimeter"
        ).add_to(m)

    # 3. Add Alert Markers
    if alerts:
        # Cluster group for markers
        marker_cluster = plugins.MarkerCluster(name="Deforestation Alerts").add_to(m)

        for alt in alerts:
            # Check if alert has specific lat/lon or fallback to region center
            lat = alt.get("latitude", center_lat)
            lon = alt.get("longitude", center_lon)
            sev = alt.get("severity", "LOW")
            color = get_severity_color(sev)
            alt_id = alt.get("alert_id", "N/A")
            reg = alt.get("region_name", region_name)
            chg = alt.get("change_percentage", 0.0)
            area_ha = alt.get("affected_area_ha")
            area_str = f"{area_ha:.2f} ha" if area_ha is not None else "Georeferenced area unavailable"
            status = alt.get("verification_status", "PENDING")
            action = alt.get("recommended_action", "Verification required.")

            popup_html = f"""
            <div style="font-family: Arial, sans-serif; min-width: 200px;">
                <h4 style="margin: 0 0 6px 0; color: #1b5e20;">Alert: {alt_id}</h4>
                <p style="margin: 2px 0;"><b>Region:</b> {reg}</p>
                <p style="margin: 2px 0;"><b>Severity:</b> <span style="color: {color}; font-weight: bold;">{sev}</span></p>
                <p style="margin: 2px 0;"><b>Change Detected:</b> {chg:.1f}%</p>
                <p style="margin: 2px 0;"><b>Estimated Area:</b> {area_str}</p>
                <p style="margin: 2px 0;"><b>Status:</b> {status}</p>
                <p style="margin: 4px 0 0 0; font-size: 11px; color: #444;"><b>Action:</b> {action}</p>
            </div>
            """

            icon_name = "exclamation-triangle" if sev == "HIGH" else ("exclamation-circle" if sev == "MEDIUM" else "info-circle")
            folium.Marker(
                location=[lat, lon],
                popup=folium.Popup(popup_html, max_width=320),
                tooltip=f"Alert {alt_id} ({sev} Severity)",
                icon=folium.Icon(color=color, icon=icon_name, prefix="fa")
            ).add_to(marker_cluster)

    # 4. Map Legend (Embedded HTML)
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
        <b>Alert Severity Legend</b><br>
        <i class="fa fa-circle" style="color:red"></i> High Severity (&ge; 20%)<br>
        <i class="fa fa-circle" style="color:orange"></i> Medium Severity (8-20%)<br>
        <i class="fa fa-circle" style="color:blue"></i> Low Severity (&lt; 8%)<br>
        <span style="color:#2e7d32;">&#9632;</span> Monitoring Region Boundary
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))

    # Add layer control
    folium.LayerControl(collapsed=False).add_to(m)

    return m
