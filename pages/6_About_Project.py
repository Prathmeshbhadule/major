"""
ForestGuard AI - Technical Architecture, System Governance & Academic Documentation
Multi-Source Remote Sensing & Machine Learning.
"""

import streamlit as st
from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header

st.set_page_config(
    page_title="About Project | ForestGuard AI",
    page_icon="📖",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("Technical Architecture & System Governance", "ForestGuard AI: AI-Based Illegal Deforestation Detection, Risk Prediction & Prevention")

col_main, col_info = st.columns([3, 2])

with col_main:
    st.markdown("""
    ### 🌲 System Architecture & Operational Workflow
    **ForestGuard AI** implements an end-to-end autonomous decision-support pipeline structured across 6 core functional phases:
    
    $$\\text{Satellite Data} \\longrightarrow \\text{Change Detection} \\longrightarrow \\text{Alert Generation} \\longrightarrow \\text{Risk Prediction} \\longrightarrow \\text{Prevention Prioritization} \\longrightarrow \\text{Interactive GIS Dashboard}$$

    ---

    ### 🛰️ Official Data Sources & Scientific Integration

    1. **Sentinel-2 Surface Reflectance Harmonized (ESA / Copernicus)**
       - Earth Engine Asset: `COPERNICUS/S2_SR_HARMONIZED`
       - Primary multispectral optical imagery at 10m/20m spatial resolution.
       - Level-2A bottom-of-atmosphere surface reflectance with SCL / QA60 cloud-shadow masking.

    2. **Sentinel-1 Ground Range Detected (GRD - SAR Microwave)**
       - Earth Engine Asset: `COPERNICUS/S1_GRD`
       - All-weather synthetic aperture radar backscatter (VV/VH polarizations) for cloud-penetrating canopy moisture and roughness monitoring.

    3. **Hansen Global Forest Change (UMD / Google / USGS / NASA)**
       - Earth Engine Asset: `UMD/hansen/global_forest_change_2025_v1_13`
       - Multi-decadal historical reference layers (`treecover2000`, `loss`, `lossyear`, `gain`).
       - Used exclusively as a retrospective baseline; explicitly documented as not being a real-time alerting feed.

    4. **Protected Planet / World Database on Protected Areas (UNEP-WCMC / IUCN)**
       - Portal: `https://www.protectedplanet.net/`
       - Boundary geometries for National Parks, Tiger Reserves, and Wildlife Sanctuaries.

    5. **Global Forest Watch (GFW) & NASA FIRMS Thermal Anomalies**
       - GFW API: `https://data-api.globalforestwatch.org/`
       - NASA FIRMS: `https://firms.modaps.eosdis.nasa.gov/api/area/`
       - Active thermal hotspot correlation for rapid fire vs logging differentiation.

    ---

    ### 🔬 Core Algorithmic Formulations

    #### 1. Normalized Difference Vegetation Index (NDVI)
    $$\\text{NDVI} = \\frac{\\text{NIR} (\\text{Band 8}) - \\text{Red} (\\text{Band 4})}{\\text{NIR} (\\text{Band 8}) + \\text{Red} (\\text{Band 4})}$$
    Canopy disturbance condition:
    $$d\\text{NDVI} = \\text{NDVI}_{T_1} - \\text{NDVI}_{T_2} \\ge \\tau_{\\text{drop}} \\quad (\\tau_{\\text{drop}} = 0.20)$$

    #### 2. AI Deforestation Risk Prediction (Random Forest)
    Trained on lagged spatial features at $T$ to predict binary disturbance at $T+1$:
    $$P(Y_{T+1} = 1 \\mid X_T) = f_{\\text{RF}}(X_{\\text{prev\\_loss}}, X_{\\text{edge}}, X_{\\text{ndvi}}, X_{\\text{roads}}, X_{\\text{slope}}, X_{\\text{pa}})$$

    #### 3. Multi-Criteria Prevention Prioritization (MCDA)
    $$\\text{Priority Score} = w_{\\text{risk}} S_{\\text{risk}} + w_{\\text{dist}} S_{\\text{dist}} + w_{\\text{pa}} S_{\\text{pa}} + w_{\\text{acc}} S_{\\text{acc}}$$
    Normalized to $[0.0, 1.0]$ to rank patrol inspection quadrants for field rangers.
    """)

with col_info:
    st.markdown("""
    ### 💻 Technology Stack
    | Layer | Technology |
    | :--- | :--- |
    | **Language** | Python 3.11 |
    | **Framework** | Streamlit (Multi-Page Architecture) |
    | **Raster GIS** | Rasterio, Affine, Pillow |
    | **Vector GIS** | GeoPandas, Shapely, PyProj |
    | **Machine Learning**| Scikit-learn (Random Forest, Logistic) |
    | **Interactive Maps**| Folium, Streamlit-Folium |
    | **Database** | SQLite3 (Parameterized SQL) |
    | **Satellite API** | Google Earth Engine Python API |
    | **Configuration** | PyYAML (`configs/aoi.yaml`) |
    | **Test Engine** | Pytest (16 automated tests) |

    ---

    ### ⚖️ Legal & Governance Protocol
    - **Academic Decision Support:** The system empowers conservation personnel with prioritized inspection targets. It does not automate punitive sanctions or dispatch armed enforcement.
    - **Indicator vs Criminal Determination:** Canopy loss indicates biophysical alteration; legal violation requires checking forestry concessions, land title records, and ground truth.
    - **Area Precision:** Physical area in hectares is computed exclusively through projected coordinate systems (UTM Zone 43N). Zero fabricated metrics are ever reported.
    """)
