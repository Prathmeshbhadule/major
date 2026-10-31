# 🌲 ForestGuard AI: AI-Based System for Illegal Deforestation Detection, Risk Prediction, and Prevention

[![Python Version](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/Framework-Streamlit-red.svg)](https://streamlit.io/)
[![Geospatial](https://img.shields.io/badge/Geospatial-Rasterio%20%7C%20GeoPandas-green.svg)](https://geopandas.org/)
[![Machine Learning](https://img.shields.io/badge/ML-Scikit--Learn%20Random%20Forest-orange.svg)](https://scikit-learn.org/)
[![Testing](https://img.shields.io/badge/Testing-Pytest%20(16%20Passed)-brightgreen.svg)](https://pytest.org/)

**Autonomous Earth-Observation & AI Decision Support System**  
An autonomous Earth-observation decision-support system that detects potential forest-cover loss using multi-temporal satellite imagery, screens incidents against protected-area boundaries, predicts geographical deforestation risk using machine learning, and prioritizes zones for ground verification.

---

## 1. System Architecture & Workflow

ForestGuard AI implements a 6-stage end-to-end processing pipeline:

```
+-------------------------------------------------------------------------------------------------------+
|                                    FORESTGUARD AI ARCHITECTURE                                        |
+-------------------------------------------------------------------------------------------------------+
|                                                                                                       |
|  [ Stage 1: Satellite Ingestion ]                                                                    |
|  - Google Earth Engine (Sentinel-2 MSI Level-2A SR) / Verified Local Offline GeoTIFFs                |
|  - SCL / QA60 Scene Classification Cloud & Shadow Masking                                             |
|  - Bi-Temporal Median Compositing (Period T1 vs Period T2)                                            |
|                                     │                                                                 |
|                                     ▼                                                                 |
|  [ Stage 2: Forest-Change Detection ]                                                                  |
|  - Normalized Difference Vegetation Index: NDVI = (NIR - Red) / (NIR + Red)                           |
|  - Canopy Disturbance Difference: dNDVI = NDVI_T1 - NDVI_T2 >= 0.20                                   |
|  - Minimum-Area & Morphological Cluster Filtering                                                     |
|  - Connected-Component Vector Polygonization & Metric Area Calculation (Hectares via UTM)             |
|                                     │                                                                 |
|                                     ▼                                                                 |
|  [ Stage 3: Protected-Area Screening ]                                                                |
|  - World Database on Protected Areas (WDPA) / Protected Planet Schema Boundary Ingestion              |
|  - Spatial Intersection (Core Sanctuary vs Eco-Sensitive Buffer vs Outside Reserve)                  |
|  - Non-Criminal Indicator Categorization & Disclaimers                                                |
|                                     │                                                                 |
|                                     ▼                                                                 |
|  [ Stage 4: Historical Reference Analysis ]                                                           |
|  - Hansen Global Forest Change (UMD 2025 Release) Multidecadal Loss Baseline                          |
|                                     │                                                                 |
|                                     ▼                                                                 |
|  [ Stage 5: AI Deforestation Risk Prediction ]                                                        |
|  - Regular Analytical Cell Grid Generation across Area of Interest (AOI)                              |
|  - Lagged Feature Engineering (Proximity to Roads, Forest Edge Distance, Prior Loss Density, Slope)   |
|  - Random Forest Classifier (Balanced Cost-Sensitive Weighting)                                       |
|  - Calibrated Continuous Risk Probability Heatmap Generation                                          |
|                                     │                                                                 |
|                                     ▼                                                                 |
|  [ Stage 6: Prevention Prioritization ]                                                               |
|  - Multi-Criteria Decision Analysis (MCDA) Normalized Weighted Ranking Score                          |
|  - Ranked Patrol Inspection Priority Table (HIGH, MEDIUM, ROUTINE Surveillance)                       |
|  - Actionable Field Protocols for Forest Rangers                                                      |
|                                     │                                                                 |
|                                     ▼                                                                 |
|  [ Stage 7: Interactive GIS Dashboard ]                                                               |
|  - Multi-Page Streamlit Console with Folium Interactive Satellite Maps & Layer Controls               |
|  - SQLite3 Parameterized Storage, Exportable GeoJSON Disturbance Polygons & CSV Tables                |
|                                                                                                       |
+-------------------------------------------------------------------------------------------------------+
```

---

## 2. Official Data Sources

The project integrates data from official geospatial and remote-sensing repositories:

| Source | Collection / Asset Name | Primary Role |
| :--- | :--- | :--- |
| **Copernicus Sentinel-2** | `COPERNICUS/S2_SR_HARMONIZED` | Primary multi-spectral optical surface reflectance (10m resolution, B2/B3/B4/B8/SCL) |
| **Copernicus Sentinel-1** | `COPERNICUS/S1_GRD` | All-weather C-band synthetic aperture radar backscatter (cloud-penetrating extension) |
| **Hansen Global Forest Change** | `UMD/hansen/global_forest_change_2025_v1_13` | Historical forest loss reference baseline (`treecover2000`, `loss`, `lossyear`) |
| **Protected Planet (WDPA)** | UNEP-WCMC / IUCN Protected Area Shapefiles | Administrative sanctuary boundaries for Core Critical Habitat and Buffer zones |
| **NASA FIRMS** | MODIS / VIIRS Active Fire Area API | Thermal anomaly screening to differentiate wildfire clearing from logging |
| **Global Forest Watch** | GFW Open Data API | Regional deforestation alert benchmarks |

---

## 3. Geographical Study Area (AOI)

The study area is fully configurable via `configs/aoi.yaml`.  
By default, the system provides a demonstration study area in the **Melghat Forest Region, Amravati District, Maharashtra, India** (*explicitly labelled as a placeholder until official cadastral forest boundaries are ground-verified*):

- **Study Area Name:** Melghat Forest Region, Maharashtra (Placeholder Study Area)
- **Bounding Box (WGS84 Degrees):**
  - Minimum Longitude: `77.1500° E`
  - Minimum Latitude: `21.4000° N`
  - Maximum Longitude: `77.2500° E`
  - Maximum Latitude: `21.5000° N`
- **Projected Metric CRS:** `EPSG:32643` (UTM Zone 43N for accurate metric area calculation in central India)
- **Baseline Observation Period:** `2023-01-01` to `2023-05-31`
- **Target Observation Period:** `2024-01-01` to `2024-05-31`

---

## 4. Project Structure

```
forestwatch-ai/
│
├── app.py                         # Streamlit application portal & routing entrypoint
├── run_pipeline.py                # Command-line automated end-to-end monitoring pipeline
├── requirements.txt               # Documented Python dependencies
├── conftest.py                    # Pytest project path configuration
├── README.md                      # Comprehensive academic & technical guide
├── .env.example                   # Environment variable template
├── .gitignore                     # Git exclusion rules for large rasters & databases
│
├── configs/
│   └── aoi.yaml                   # Study area coordinates, dates, and algorithm parameters
│
├── src/                           # Core algorithmic pipeline modules
│   ├── __init__.py
│   ├── gee_client.py              # Earth Engine client with cloud masking & offline fallback
│   ├── change_detection.py        # Bi-temporal NDVI difference, polygonization & metric area
│   ├── historical_data.py         # Hansen GFC inspection, baselines & limitations
│   ├── protected_area.py          # Boundary screening, reprojecting & inside/outside stats
│   ├── risk_prediction.py         # Spatial grid, feature engineering & Random Forest model
│   ├── prevention.py              # Multi-criteria decision analysis (MCDA) priority ranking
│   └── evaluation.py              # Precision, recall, F1, PR curves & diagnostic charts
│
├── modules/                       # UI integration & database access modules
│   ├── __init__.py
│   ├── database.py                # SQLite3 persistent storage with parameterized SQL queries
│   ├── image_processing.py        # Raster format normalization, array conversion & overlay
│   ├── change_detection.py        # RGB difference and NDVI processing functions
│   ├── area_calculation.py        # CRS-aware hectare & square kilometer area calculator
│   ├── alert_generation.py        # Threshold-based alerts (LOW, MEDIUM, HIGH severity)
│   ├── map_visualization.py       # Folium mapping engine with layer controls
│   ├── report_generation.py       # Markdown and CSV report exporter
│   ├── demo_loader.py             # Offline demonstration data seeder
│   └── ui_common.py               # Custom forest-green GIS theming & session state
│
├── pages/                         # Streamlit multi-page interface
│   ├── 1_Dashboard.py             # Executive surveillance dashboard & KPIs
│   ├── 2_Satellite_Data.py        # Multi-temporal satellite data acquisition & GEE query
│   ├── 3_Change_Detection.py      # Interactive change-detection workspace & raster exports
│   ├── 4_Alerts.py                # Ranger alert registry, review workflow & status update
│   ├── 5_Interactive_Map.py       # Folium GIS map with AOI, polygons, PA & priority cells
│   ├── 6_About_Project.py         # Project architecture, data source links & governance
│   └── 7_Risk_and_Prevention.py   # AI risk prediction, feature importances & historical replay
│
├── data/
│   ├── raw/                       # Directory for uncalibrated satellite imagery
│   ├── processed/                 # Intermediate processed composites
│   ├── reference/                 # Reference protected-area and Hansen historical GeoJSONs
│   │   ├── protected_areas.geojson
│   │   └── hansen_loss_ref.geojson
│   └── samples/                   # Bundled offline demonstration GeoTIFFs and RGB scenes
│       ├── datasets.json
│       ├── demo_sentinel2_2023_melghat.tif
│       ├── demo_sentinel2_2024_melghat.tif
│       ├── demo_forest_2023_early.png
│       ├── demo_forest_2024_late.png
│       └── demo_ground_truth_mask.png
│
├── models/
│   ├── risk_model_rf.joblib       # Persisted Random Forest classifier
│   └── risk_model_rf_metrics.json # Model validation metrics and feature importances
│
├── outputs/
│   ├── maps/                      # Map export renders
│   ├── reports/                   # Model diagnostic plots and evaluation markdown reports
│   │   ├── model_evaluation.png
│   │   └── evaluation_summary.md
│   └── tables/                    # Exported GeoJSON vectors and CSV prioritization tables
│       ├── candidate_disturbances.geojson
│       ├── prevention_priorities.csv
│       └── prevention_priorities.geojson
│
└── tests/                         # Automated unit and integration test suite
    ├── test_alert_generation.py   # Alert threshold, severity and persistence tests
    ├── test_area_calculation.py   # Projected CRS, geographic CRS and no-georef tests
    ├── test_change_detection.py   # Format validation, NDVI calculation & zero-div tests
    └── test_risk_and_prevention.py# Protected area overlay, RF risk training & MCDA tests
```

---

## 5. Installation Instructions

### Prerequisites
- Python 3.11.x installed on your operating system.
- Git (optional, for repository management).

### Windows Installation
```powershell
# 1. Open PowerShell and navigate to the project directory
cd E:\Third_Year\major

# 2. Create a Python virtual environment (recommended)
python -m venv .venv

# 3. Activate the virtual environment
.venv\Scripts\Activate.ps1

# 4. Install dependencies
pip install -r requirements.txt
```

### Linux / macOS Installation
```bash
# 1. Navigate to the project directory
cd /path/to/forestwatch-ai

# 2. Create a virtual environment
python3 -m venv .venv

# 3. Activate the virtual environment
source .venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt
```

---

## 6. How to Run the System

### Option A: Execute the Automated Pipeline (Command Line)
To execute the complete end-to-end pipeline (Data Ingestion $\rightarrow$ Change Detection $\rightarrow$ Protected-Area Screening $\rightarrow$ AI Risk Model Training $\rightarrow$ Prevention Prioritization $\rightarrow$ Evaluation Reports):

```powershell
python run_pipeline.py
```
*Execution takes approximately 5–8 seconds and updates all GeoJSON vectors, CSV prioritization tables, and trained models.*

### Option B: Launch the Interactive Web Dashboard
To start the multi-page Streamlit GIS interface:

```powershell
streamlit run app.py
```
Streamlit will launch locally at:
👉 **`http://localhost:8501`**

---

## 7. System Demonstration Guide

When presenting the project or performing a live walk-through:

1. **Start the Dashboard:** Run `streamlit run app.py` and open `http://localhost:8501`.
2. **Review Mode Badge:** Notice the top right badge displaying `DEMO MODE (Offline)`. Emphasize that the entire system functions 100% offline without mandatory cloud credentials, ensuring reliability.
3. **Inspect the Executive Dashboard:** Point to the KPI metric cards showing:
   - Study Area: *Melghat Forest Region (Placeholder Boundary)*
   - Candidate Disturbance Regions: *2 contiguous polygons (212.17 ha)*
   - Core Tiger Sanctuary Overlap: *Both patches flagged inside core conservation habitat*
   - Latest Observation Date vs. Processing Date distinction.
4. **Demonstrate Change Detection:** Open the `Change Detection` page from the sidebar:
   - Toggle between **Approach A (RGB Image Difference)** and **Approach B (Multispectral NDVI)**.
   - Adjust the sensitivity threshold slider and observe the real-time thresholded change mask and bright red canopy clearance overlay.
   - Download the generated GeoJSON vector polygons and summary reports.
5. **Demonstrate AI Risk Prediction & Prevention:** Navigate to `Risk & Prevention`:
   - Inspect the **Random Forest feature importance chart** showing that prior disturbance density and proximity to access roads are top risk drivers.
   - View the **Multi-Criteria Prevention Prioritization table** ranking monitoring cells by urgency.
   - Switch to the **Model Validation & Diagnostics** tab to show empirical Precision-Recall curves and Calibration evaluation.
   - Demonstrate the **Simulated Historical Replay slider** showing canopy evolution across time steps.
6. **Show Interactive Geospatial GIS Map:** Open `Interactive Map`:
   - Toggle between Satellite (Esri), Street, and CartoDB basemaps.
   - Inspect the green Protected Sanctuary perimeters, the red Candidate Disturbance polygons, and the clustered alert markers.
   - Click an alert marker to inspect the popup showing exact detected change, affected area in hectares, and recommended field actions.
7. **Show Automated Pipeline Execution & Unit Tests:** Open your terminal and run:
   ```powershell
   pytest -v
   ```
   *Show that all 16 automated tests pass with 100% success.*

---

## 8. Optional: Configuring Live Google Earth Engine

The system is architected with graceful degradation: it operates out-of-the-box using verified bundled Sentinel-2 rasters. If live Google Earth Engine querying is desired:

1. Register for Google Earth Engine at [https://earthengine.google.com/signup/](https://earthengine.google.com/signup/).
2. Create a Google Cloud Project with the Earth Engine API enabled.
3. Authenticate locally by running:
   ```powershell
   earthengine authenticate
   ```
4. Copy `.env.example` to `.env` and set your Cloud Project ID:
   ```ini
   FORESTWATCH_MODE=LIVE
   EE_PROJECT_ID=your-google-cloud-project-id
   ```
5. Restart Streamlit or run `python run_pipeline.py`. The GEE client will automatically authenticate and stream live Sentinel-2 Level-2A composites.

---

## 9. Scientific Governance & Limitations

- **Screening Indicator Only:** Spectral variance, NDVI drops, and machine-learning risk scores indicate potential biophysical disturbance; they do not independently prove illegal logging or criminal acts.
- **Mandatory Ground Verification:** Field inspection by authorized forest beat officers is strictly recommended before administrative or legal actions are taken.
- **Metric Area Honesty:** Real ground surface area in hectares is computed exclusively when valid georeferenced raster metadata (GeoTIFF) is supplied. Uncalibrated RGB images report pixel counts and proportions only, with zero fabricated measurements.
- **Environmental Confounders:** Seasonal deciduous leaf-drop, agricultural harvest cycles, and cloud shadows are documented as potential visual confounders.

---

## 10. Automated Test Results

The test suite validates image loading, dimension validation, NDVI calculations, division-by-zero handling, projected and geographic area formulas, alert threshold behavior, protected-area screening, Random Forest risk modeling, and prevention prioritization:

```
tests/test_alert_generation.py::test_no_alert_when_change_below_threshold PASSED
tests/test_alert_generation.py::test_low_severity_alert_generation PASSED
tests/test_alert_generation.py::test_high_severity_alert_generation PASSED
tests/test_area_calculation.py::test_area_calculation_with_valid_geospatial_metadata PASSED
tests/test_area_calculation.py::test_area_calculation_geographic_crs PASSED
tests/test_area_calculation.py::test_area_unavailable_for_ordinary_images PASSED
tests/test_change_detection.py::test_valid_image_loading PASSED
tests/test_change_detection.py::test_invalid_image_handling PASSED
tests/test_change_detection.py::test_image_dimension_validation_and_alignment PASSED
tests/test_change_detection.py::test_image_difference_calculation PASSED
tests/test_change_detection.py::test_threshold_behavior PASSED
tests/test_change_detection.py::test_ndvi_calculation_and_zero_division PASSED
tests/test_change_detection.py::test_bitemporal_ndvi_change_detection PASSED
tests/test_risk_and_prevention.py::test_protected_area_screening PASSED
tests/test_risk_and_prevention.py::test_risk_predictor_training_and_prediction PASSED
tests/test_risk_and_prevention.py::test_prevention_prioritizer_mcda PASSED

============================= 16 passed in 7.40s =============================
```

---

## 11. Future Roadmap & Planned Extensions

- [ ] **Sentinel-1 SAR Fusion:** Combine optical Sentinel-2 NDVI with Sentinel-1 dual-polarization (VV/VH) radar backscatter ratio to penetrate persistent monsoon cloud cover.
- [ ] **Automated Ranger SMS / Webhook Dispatch:** Integrate Twilio or government SMS gateways for instant automated dispatch upon high-severity alert triggers.
- [ ] **Bioacoustic Sensor Fusion:** Ingest audio streams from edge IoT listening posts and classify chainsaw/vehicle engine acoustic signatures using 1D convolutional neural networks.
- [ ] **Drone Flight Path Generation:** Generate autonomous UAV survey waypoints directly exported as KML/GPX from high-priority prevention cells.
#   m a j o r  
 