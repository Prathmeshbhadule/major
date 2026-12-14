# ForestGuard AI — AI-Based System for Illegal Deforestation Detection, Risk Prediction, and Prevention

[![Python Version](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![Framework](https://img.shields.io/badge/Framework-Streamlit-red.svg)](https://streamlit.io/)
[![Geospatial](https://img.shields.io/badge/Geospatial-Rasterio%20%7C%20GeoPandas-green.svg)](https://geopandas.org/)
[![Machine Learning](https://img.shields.io/badge/ML-Scikit--Learn%20Random%20Forest-orange.svg)](https://scikit-learn.org/)
[![Testing](https://img.shields.io/badge/Testing-Pytest%20(27%20Passed)-brightgreen.svg)](https://pytest.org/)

**Pan-India Earth-Observation, Illegality Screening & AI Decision-Support Platform**  
An end-to-end geospatial monitoring prototype that detects potential forest-cover loss using bi-temporal satellite imagery, screens candidate clearings across five legal/environmental/geometric parameters, predicts future disturbance susceptibility with Random Forest, prioritizes zones for field verification, and surfaces results in a multi-page Streamlit GIS dashboard with global Light/Dark themes and user authentication.

---

## 1. System Architecture & Workflow

ForestGuard AI executes a modular, 7-stage automated pipeline:

```text
+-------------------------------------------------------------------------------------------------------+
|                                    FORESTGUARD AI ARCHITECTURE                                        |
+-------------------------------------------------------------------------------------------------------+
|                                                                                                       |
|  [ Stage 1: Satellite Data Acquisition ]                                                              |
|  - Live Google Earth Engine (COPERNICUS/S2_SR_HARMONIZED) across Pan-India (28 States & 8 UTs)       |
|  - SCL / QA60 Cloud & Cloud-Shadow Masking + Rolling Real-Time Comparison Windows                    |
|  - Local PNG / JPEG / GeoTIFF Upload & Bundled Offline Sample Datasets                                |
|                                     |                                                                 |
|                                     v                                                                 |
|  [ Stage 2: Bi-Temporal Forest-Change Detection ]                                                     |
|  - Approach A: RGB Image Difference | Approach B: Multispectral NDVI = (NIR - Red) / (NIR + Red)     |
|  - Canopy Loss Mask (dNDVI = NDVI_T1 - NDVI_T2 >= Threshold) & Morphological Noise Filtering          |
|  - Connected-Component Vector Polygonization & Dynamic CRS Area (UTM 42N-47N / India LCC EPSG:7755)   |
|                                     |                                                                 |
|                                     v                                                                 |
|  [ Stage 3: Protected-Area & 5-Parameter Illegality Screening ]                                       |
|  - (1) WCMC/WDPA Sanctuary Overlay (Core vs Buffer vs Outside, weight 0.35)                          |
|  - (2) ESA WorldCover v200 Forest vs Cropland Exclusion (weight 0.20)                                |
|  - (3) NASA FIRMS Active Thermal Fire Exclusion (weight 0.15)                                        |
|  - (4) Geometric Rectangularity Signature: Area / MinimumRotatedRectangleArea (weight 0.15)          |
|  - (5) Approved Clearances / Permits GeoJSON Check (weight 0.15 -> PERMITTED_ACTIVITY override)      |
|                                     |                                                                 |
|                                     v                                                                 |
|  [ Stage 4: Historical Forest-Loss Reference ]                                                        |
|  - Hansen Global Forest Change (UMD/hansen/global_forest_change_2025_v1_13) Reference Baseline        |
|                                     |                                                                 |
|                                     v                                                                 |
|  [ Stage 5: AI Deforestation Risk Prediction ]                                                        |
|  - Analytical Cell Grid across AOI + Spatial/Environmental Feature Engineering                        |
|  - Balanced Random Forest Classifier + Precision / Recall / F1 / ROC-AUC / Calibration Plots          |
|                                     |                                                                 |
|                                     v                                                                 |
|  [ Stage 6: Prevention Prioritization (MCDA) ]                                                        |
|  - Normalized Weighted Scoring (Predicted Risk, Recent Disturbance, Protected-Area Proximity)         |
|  - Actionable Inspection Priority Categories (HIGH_PRIORITY, MEDIUM_PRIORITY, ROUTINE)                |
|                                     |                                                                 |
|                                     v                                                                 |
|  [ Stage 7: Multi-Page Streamlit GIS Console ]                                                        |
|  - Register / Login Auth Portal (Salted PBKDF2-HMAC-SHA256) + SQLite Persistence                      |
|  - Global Top-Bar Light/Dark Theme Toggle Synced Across All Modules                                   |
|  - Folium Interactive Maps (Live Sentinel-2 XYZ Tiles, WDPA, Disturbances & Priority Markers)         |
+-------------------------------------------------------------------------------------------------------+
```

---

## 2. Key Capabilities

### A. Pan-India Surveillance & Rolling Real-Time Windows
- Supports **All-India national state-level screening** across 28 States and 8 Union Territories ([data/reference/india_states.geojson](data/reference/india_states.geojson)) plus preset forest reserves across Central India, the Western Ghats, the Northeast, the Himalayas, Eastern Highlands, and Coastal Mangroves ([modules/india_regions.py](modules/india_regions.py)).
- Automatically selects metric CRS per bounding box (`EPSG:32642` through `EPSG:32647` for regional zones, or `EPSG:7755` India NSF LCC for multi-zone spans) and dynamically scales GEE export resolution (`recommend_scale_for_bbox`) for large extents.
- Uses rolling prior-year same-season comparison windows (`get_realtime_comparison_windows()`) alongside configurable date ranges in `configs/aoi.yaml`.

### B. 5-Parameter Illegality Screening Engine ([src/legality_screening.py](src/legality_screening.py))
Computes an explainable **`illegality_suspicion_score` (`0.00–1.00`)** and administrative **`legality_screening_status`** for every detected disturbance polygon:
1. **Protected-Area Legal Status (`0.35`)**: Core sanctuary vs. buffer/within vs. outside reserve boundaries (`WCMC/WDPA`).
2. **Land-Cover Forest vs. Cropland Exclusion (`0.20`)**: Queries `ESA/WorldCover/v200` via `GEEClient.get_legality_context_gee()` to separate tree-cover loss from seasonal cropland harvest cycles (with offline neutral fallback).
3. **Natural Wildfire Exclusion (`0.15`)**: Checks `FIRMS` active fire hotspots during the observation window to distinguish thermal wildfire events from mechanical clearing.
4. **Geometric Clearing Signature (`0.15`)**: Calculates polygon rectangularity (`Area / MinimumRotatedRectangleArea`) and patch size in projected metric coordinates.
5. **Approved Permits / Clearances Cross-Check (`0.15`)**: Intersects against optional `data/reference/approved_clearances.geojson`, overriding matched polygons to `PERMITTED_ACTIVITY`.

Screening classifications:
- `HIGH_ILLEGALITY_SUSPICION`
- `MODERATE_SUSPICION_PERMIT_CHECK`
- `LIKELY_NATURAL_OR_AGRICULTURAL`
- `PERMITTED_ACTIVITY`

### C. Global Light/Dark Theme & Analyst Authentication
- **Global Theme Synchronization ([modules/ui_common.py](modules/ui_common.py))**: Monochrome black-and-white Sun/Moon toggle located in the top navigation bar across every module, synced globally via non-widget session state and SQLite (`app_settings` + `users.preferred_theme`) so theme changes apply seamlessly across all pages.
- **Authentication Portal ([modules/auth.py](modules/auth.py), [modules/database.py](modules/database.py))**:
  - **Register**: Full name, email validation, operational role (`Forest Analyst`, `Field Ranger`, `GIS Researcher`, `Administrator`), and password confirmation stored with salted `PBKDF2-HMAC-SHA256` (`200,000` iterations).
  - **Login**: Credential verification, top-bar active user indicator, top-bar **Logout**, and a **Quick Demo Analyst Sign-In** (`analyst@forestguard.in` / `Forest@2026`) for immediate evaluation.

---

## 3. Official Data Sources

| Source | Collection / Asset Name | Role in Pipeline |
| :--- | :--- | :--- |
| **Copernicus Sentinel-2** | `COPERNICUS/S2_SR_HARMONIZED` | Primary multi-spectral surface reflectance (`B2`, `B3`, `B4`, `B8`, `SCL`) |
| **ESA WorldCover v200** | `ESA/WorldCover/v200` | Land-cover verification (tree cover vs. cropland exclusion) |
| **NASA FIRMS** | `FIRMS` | Active thermal anomaly screening to flag wildfire vs. mechanical clearing |
| **Protected Planet (WDPA)** | `WCMC/WDPA/current/polygons` | Protected sanctuary core & buffer boundary intersection |
| **Hansen Global Forest Change** | `UMD/hansen/global_forest_change_2025_v1_13` | Historical forest-loss reference baseline (`treecover2000`, `loss`, `lossyear`) |
| **Copernicus Sentinel-1** | `COPERNICUS/S1_GRD` | Optional C-band SAR microwave extension for cloud-prone regions |

---

## 4. Geographical Study Area Configuration

Study area defaults are stored in `configs/aoi.yaml` and can be overridden interactively on the **Satellite Data** and **Interactive Map** pages:

- **Network Mode:** `Pan-India Forest Surveillance Network (28 States & 8 UTs)`
- **Default Inspection Bounding Box (Melghat Sector, Maharashtra):** `[77.1500, 21.4000, 77.2500, 21.5000]` *(placeholder AOI coordinates until ground-verified cadastral boundaries are supplied)*
- **Geographic / Metric CRS:** `EPSG:4326` input with dynamic `AUTO` projection (`EPSG:32642–32647` / `EPSG:7755`)
- **Comparison Windows:** Rolling real-time (`use_realtime_rolling: true`, `lookback_days: 90`) comparing current year against prior-year same-season baseline

---

## 5. Project Structure

```text
major/
│
├── app.py                              # Streamlit entrypoint & routing to Dashboard
├── run_pipeline.py                     # End-to-end CLI pipeline (Stages 1-7)
├── requirements.txt                    # Python package dependencies
├── conftest.py                         # Pytest path setup
├── README.md                           # Project documentation
├── .env.example                        # Environment variable template
├── .gitignore                          # Excludes venvs, .env, SQLite DBs & raw rasters
│
├── .streamlit/
│   └── config.toml                     # Streamlit base theme configuration
│
├── configs/
│   └── aoi.yaml                        # AOI bounds, rolling dates, model & MCDA weights
│
├── src/                                # Core geospatial & ML pipeline engines
│   ├── __init__.py
│   ├── gee_client.py                   # GEE auth, Sentinel-2/WDPA/WorldCover/FIRMS & Pan-India scan
│   ├── change_detection.py             # Bi-temporal NDVI difference, polygonization & GeoJSON export
│   ├── protected_area.py               # WDPA boundary ingestion & core/buffer spatial overlay
│   ├── legality_screening.py           # 5-parameter illegality suspicion scoring engine
│   ├── historical_data.py              # Hansen GFC reference loading & limitations analysis
│   ├── risk_prediction.py              # Spatial grid features & Random Forest risk model
│   ├── prevention.py                   # MCDA weighted patrol & field inspection prioritization
│   └── evaluation.py                   # Model metrics, PR/calibration diagnostics & markdown report
│
├── modules/                            # Dashboard logic, auth, DB & UI components
│   ├── __init__.py
│   ├── auth.py                         # Salted PBKDF2 hashing, register/login & demo account seeding
│   ├── database.py                     # SQLite3 tables (analyses, alerts, users, app_settings)
│   ├── ui_common.py                    # Global Light/Dark CSS, top-bar Sun/Moon toggle & auth gate
│   ├── india_regions.py                # 28 States/8 UTs bboxes, reserves, UTM selector & rolling dates
│   ├── satellite_data.py               # Upload validation, metadata extraction & GEE status checks
│   ├── image_processing.py             # Rasterio/OpenCV/Pillow array loading & overlay rendering
│   ├── change_detection.py             # Pixel-level RGB difference & safe NDVI computation
│   ├── area_calculation.py             # CRS-aware hectare & sq km area calculations
│   ├── alert_generation.py             # Alert threshold evaluation, severity & SQLite persistence
│   ├── map_visualization.py            # Folium interactive GIS helpers
│   ├── report_generation.py            # CSV & Markdown report exporters
│   └── demo_loader.py                  # Offline sample dataset runner & Pan-India DB seeder
│
├── pages/                              # Streamlit multi-page application
│   ├── 1_Dashboard.py                  # Executive Pan-India hero, KPIs & state-wise loss analytics
│   ├── 2_Satellite_Data.py             # Local uploads, bundled samples, live S2 fetch & state scan
│   ├── 3_Change_Detection.py           # RGB/NDVI detection, 5-parameter legality breakdown & exports
│   ├── 4_Alerts.py                     # Alert incident registry with legality score & review workflow
│   ├── 5_Interactive_Map.py            # Folium Pan-India map with live GEE tiles, WDPA & popups
│   ├── 6_About_Project.py              # System architecture, formulas, data sources & governance
│   └── 7_Risk_and_Prevention.py        # Random Forest risk tiers, MCDA dispatch & historical replay
│
├── data/
│   ├── create_sample_data.py           # Deterministic sample raster generator
│   ├── raw/                            # Downloaded Sentinel-2 GeoTIFFs (gitignored)
│   ├── processed/                      # Intermediate rasters
│   ├── reference/                      # india_states.geojson, protected_areas.geojson, hansen_loss_ref.geojson
│   └── samples/                        # Bundled offline GeoTIFF & PNG sample scenes + datasets.json
│
├── models/
│   ├── risk_model_rf.joblib            # Trained Random Forest model artifact
│   └── risk_model_rf_metrics.json      # Validation metrics & feature importances
│
├── outputs/
│   ├── changes/                        # Change mask exports
│   ├── exports/                        # Ad-hoc CSV exports
│   ├── maps/                           # Saved map outputs
│   ├── reports/                        # evaluation_summary.md, model_evaluation.png, telemetry JSONs
│   └── tables/                         # candidate_disturbances.geojson, india_state_screening.csv, prevention_priorities.*
│
└── tests/                              # Automated pytest suite (27 tests)
    ├── test_alert_generation.py        # Threshold alerts, severity tiers & DB persistence
    ├── test_area_calculation.py        # Projected/geographic CRS & non-georeferenced fallback
    ├── test_auth_and_theme.py          # PBKDF2 hashing, register/login & global theme DB persistence
    ├── test_change_detection.py        # Image loading, RGB diff, NDVI & zero-division safety
    ├── test_india_coverage.py          # Dynamic UTM zones across India & GEE scaling rules
    ├── test_legality_screening.py      # Rectangularity, permit overlap, WorldCover/FIRMS & DB migration
    └── test_risk_and_prevention.py     # PA screening, Random Forest training & MCDA prioritization
```

---

## 6. Installation Instructions

### Prerequisites
- Python **3.11** (or compatible supported version)
- Git (optional)

### Windows (PowerShell)
```powershell
cd E:\Third_Year\major
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Linux / macOS
```bash
cd /path/to/major
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

---

## 7. How to Run the Application

### Option A: Launch the Web Dashboard
```powershell
streamlit run app.py
```
Open **`http://localhost:8501`** in your browser.
- On first load, sign in on the **Login** tab using the **Quick Demo Analyst Sign-In** (`analyst@forestguard.in` / `Forest@2026`), or create a new account on the **Register** tab.
- Use the monochrome **Sun / Moon** icon toggle in the top header bar to switch between **Light** and **Dark** themes globally across all pages.

### Option B: Run the Automated End-to-End Pipeline (CLI)
```powershell
python run_pipeline.py
```
Executes Sentinel-2 acquisition (live GEE when authenticated, offline GeoTIFF fallback otherwise), NDVI change detection, WDPA protected-area overlay, 5-parameter illegality screening, Hansen reference check, Random Forest risk training, MCDA prevention prioritization, evaluation plots, and SQLite persistence.

### Option C: Run Automated Tests
```powershell
pytest -v
```

---

## 8. Optional: Configuring Live Google Earth Engine

The application runs completely offline using bundled reference datasets without API credentials. To stream live Sentinel-2 imagery, Pan-India state telemetry, `WCMC/WDPA`, `ESA/WorldCover/v200`, and `NASA FIRMS` data:

1. Register for Google Earth Engine at [https://earthengine.google.com/signup/](https://earthengine.google.com/signup/).
2. Enable the Earth Engine API in a Google Cloud Project.
3. Authenticate locally:
   ```powershell
   earthengine authenticate
   ```
4. Copy `.env.example` to `.env` and configure:
   ```ini
   FORESTWATCH_MODE=LIVE
   EE_PROJECT_ID=your-google-cloud-project-id
   ```
5. Restart Streamlit or run `python run_pipeline.py`.

---

## 9. Scientific Governance & Limitations

- **Administrative Triage, Not Legal Verdict:** Spectral variance, `dNDVI` thresholds, Random Forest risk scores, and `illegality_suspicion_score` values flag *potential* disturbance patterns for review; they do not prove illegal logging or criminal liability without permit verification and field inspection.
- **Geospatial Honesty:** Hectare and square-kilometer area measurements are reported exclusively when valid CRS/geotransform metadata (GeoTIFF) is available. Standard PNG/JPEG uploads report pixel counts and percentages only.
- **Natural & Seasonal Confounders:** Deciduous leaf-drop, crop harvesting, cloud shadows, and natural fires can produce vegetation index drops and must be verified locally.
- **Academic & Demonstration Scope:** Default coordinates and bundled demo rasters are illustrative reference data; official forest beat boundaries and PARIVESH clearance records are required for operational enforcement.

---

## 10. Automated Test Coverage

Run `pytest -v` to verify all 7 test modules (**27 tests**):
- `tests/test_alert_generation.py` — Minimum change threshold, severity levels, and SQLite alert saving
- `tests/test_area_calculation.py` — Projected CRS, geographic CRS reprojection, and non-georeferenced fallback
- `tests/test_auth_and_theme.py` — PBKDF2 password hashing, email/password validation, duplicate checks, demo seeding, and global theme SQLite persistence
- `tests/test_change_detection.py` — Image validation, alignment, RGB difference, NDVI calculation, and division-by-zero handling
- `tests/test_india_coverage.py` — Dynamic India UTM zone selection (`42N–47N`), multi-zone scaling, and Assam/Wayanad checks
- `tests/test_legality_screening.py` — Geometric rectangularity, permit GeoJSON overlap (`PERMITTED_ACTIVITY`), WorldCover + FIRMS + WDPA scoring, and legacy DB schema migration
- `tests/test_risk_and_prevention.py` — Protected-area screening, Random Forest model training/prediction, and MCDA ranking

---

## 11. Future Extensions

- [ ] **Sentinel-1 SAR Fusion:** Integrate C-band radar (`COPERNICUS/S1_GRD`) VV/VH backscatter ratios for monsoon cloud-penetrating monitoring.
- [ ] **PARIVESH Live Permit API Integration:** Connect directly to official statutory forest clearance registries where accessible.
- [ ] **Automated Ranger Dispatch Notifications:** Add authenticated webhook/SMS alerts for `HIGH_ILLEGALITY_SUSPICION` incidents.
- [ ] **Acoustic Monitoring Integration:** Classify chainsaw and logging-vehicle audio anomalies from edge acoustic sensors.
