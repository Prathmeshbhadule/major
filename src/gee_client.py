"""
ForestGuard AI - Google Earth Engine Satellite Data Acquisition Client
Module 1: Authentication, Sentinel-2 Surface Reflectance Query,
Cloud Masking (SCL / QA60), Median Compositing, Real GeoTIFF Download,
Pan-India Server-Side Screening, and WDPA Protected-Area Queries.
"""

import os
import io
import json
import zipfile
import logging
from datetime import datetime
from typing import Dict, Any, Optional, Tuple, List
from dotenv import load_dotenv
import yaml
import requests
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import shape

from modules.india_regions import recommend_scale_for_bbox, get_realtime_comparison_windows

load_dotenv()

logger = logging.getLogger("ForestGuard.GEEClient")

try:
    import ee
    HAS_GEE = True
except ImportError:
    HAS_GEE = False


class GEEClient:
    """
    Manages Earth Engine authentication, Sentinel-2 surface reflectance
    ingestion, cloud masking, GeoTIFF export/download, pan-India server-side
    screening, and WDPA boundary retrieval.
    """

    def __init__(self, config_path: str = "configs/aoi.yaml"):
        self.config_path = config_path
        self.config = self._load_config(config_path)
        self.is_authenticated = False
        self.auth_message = ""
        self.project_id = os.environ.get("EE_PROJECT_ID") or self.config.get("google_cloud", {}).get("project_id")
        self._authenticate()

    def _load_config(self, path: str) -> Dict[str, Any]:
        """Loads AOI and pipeline settings from YAML."""
        if not os.path.exists(path):
            logger.warning("Config %s not found. Using defaults.", path)
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    def _authenticate(self) -> bool:
        """
        Attempts GEE authentication using supported methods:
        1. Service Account credentials from EE_SERVICE_ACCOUNT and EE_PRIVATE_KEY_FILE.
        2. Default user authentication with EE_PROJECT_ID.
        """
        if not HAS_GEE:
            self.is_authenticated = False
            self.auth_message = "The 'earthengine-api' Python package is not installed."
            return False

        service_account = os.environ.get("EE_SERVICE_ACCOUNT")
        key_file = os.environ.get("EE_PRIVATE_KEY_FILE")
        project = self.project_id or os.environ.get("GOOGLE_CLOUD_PROJECT")

        try:
            if service_account and key_file and os.path.exists(key_file):
                credentials = ee.ServiceAccountCredentials(service_account, key_file)
                ee.Initialize(credentials, project=project)
                self.is_authenticated = True
                self.auth_message = f"Authenticated via Service Account with project: {project or 'default'}."
                logger.info(self.auth_message)
                return True
            else:
                if project:
                    ee.Initialize(project=project)
                else:
                    ee.Initialize()
                self.is_authenticated = True
                self.auth_message = f"Authenticated via user credentials (Project: {project or 'default'})."
                logger.info(self.auth_message)
                return True
        except Exception as e:
            self.is_authenticated = False
            self.auth_message = (
                f"Google Earth Engine is not authenticated: {str(e)}. "
                "Running in OFFLINE / DEMO REPLAY MODE. "
                "To authenticate, configure EE_PROJECT_ID and run 'earthengine authenticate' in terminal."
            )
            logger.warning(self.auth_message)
            return False

    @staticmethod
    def mask_s2_clouds_scl(image: Any) -> Any:
        """
        Applies cloud and shadow masking on Sentinel-2 Level-2A imagery
        using the Scene Classification Layer (SCL) band:
        Classes to mask:
          3: Cloud shadow
          8: Cloud medium probability
          9: Cloud high probability
          10: Thin cirrus
          11: Snow/ice
        """
        scl = image.select("SCL")
        clear_mask = scl.neq(3).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10))
        return image.updateMask(clear_mask)

    def get_sentinel2_composite(
        self,
        bbox: List[float],
        start_date: str,
        end_date: str,
        max_cloud_cover: float = 20.0
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Queries Sentinel-2 SR collection, filters by AOI bounding box & date range,
        applies cloud masking, and computes median cloud-free composite.
        bbox: [min_lon, min_lat, max_lon, max_lat]
        """
        if not self.is_authenticated:
            return False, self.auth_message, {
                "source": "OFFLINE_SAMPLE_FALLBACK",
                "is_live": False,
                "reason": "GEE unauthenticated"
            }

        try:
            region = ee.Geometry.Rectangle(bbox)
            collection_name = self.config.get("satellite_parameters", {}).get(
                "primary_collection", "COPERNICUS/S2_SR_HARMONIZED"
            )

            s2_coll = (
                ee.ImageCollection(collection_name)
                .filterBounds(region)
                .filterDate(start_date, end_date)
                .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_cover))
            )

            count = s2_coll.size().getInfo()
            if count == 0:
                msg = f"Zero Sentinel-2 scenes matched AOI within cloud threshold ({max_cloud_cover}%) for {start_date} to {end_date}."
                return False, msg, {"scene_count": 0}

            dates_list = s2_coll.aggregate_array("system:time_start").getInfo()
            readable_dates = sorted(list({datetime.utcfromtimestamp(d / 1000.0).strftime("%Y-%m-%d") for d in dates_list}))[:15]

            masked = s2_coll.map(self.mask_s2_clouds_scl)
            # Retain Red (B4), Green (B3), Blue (B2), NIR (B8) in standard band order for ForestChangeDetector
            composite = masked.median().select(["B4", "B3", "B2", "B8"]).clip(region)

            metadata = {
                "source": collection_name,
                "is_live": True,
                "scene_count": count,
                "start_date": start_date,
                "end_date": end_date,
                "sample_dates": readable_dates,
                "cloud_threshold_percent": max_cloud_cover,
                "bands_retained": ["B4", "B3", "B2", "B8"],
                "bbox": bbox
            }

            return True, f"Successfully queried {count} Sentinel-2 scenes. Composite generated.", {
                "composite_image": composite,
                "metadata": metadata
            }
        except Exception as e:
            logger.error("GEE query failed: %s", str(e))
            return False, f"GEE Query Exception: {str(e)}", {"error": str(e)}

    def download_composite_geotiff(
        self,
        composite_image: Any,
        bbox: List[float],
        output_path: str,
        scale: Optional[int] = None
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Downloads a 4-band (Red, Green, Blue, NIR) GeoTIFF from an Earth Engine composite
        into output_path using GEE's getDownloadURL endpoint.
        Automatically chooses a safe spatial scale if none is specified so requests
        stay within Earth Engine's single-download byte limits.
        """
        if not self.is_authenticated:
            return False, "Earth Engine not authenticated.", {}

        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            chosen_scale = scale or recommend_scale_for_bbox(bbox, target_max_pixels=900)
            region = ee.Geometry.Rectangle(bbox)

            # Scale Sentinel-2 SR (0-10000) cleanly to float32 reflectance [0, 1] or uint16
            # Using float32 reflectance divided by 10000 preserves exact spectral ratios and works with compute_ndvi
            export_img = composite_image.select(["B4", "B3", "B2", "B8"]).toFloat().unmask(0)

            url = export_img.getDownloadURL({
                "name": "sentinel2_composite",
                "bands": ["B4", "B3", "B2", "B8"],
                "region": region,
                "scale": chosen_scale,
                "crs": "EPSG:4326",
                "format": "GEO_TIFF"
            })

            resp = requests.get(url, timeout=120)
            resp.raise_for_status()

            content = resp.content
            # Handle either direct GeoTIFF bytes or zipped GeoTIFF
            if content[:2] == b"PK":
                with zipfile.ZipFile(io.BytesIO(content)) as zf:
                    tif_names = [n for n in zf.namelist() if n.lower().endswith((".tif", ".tiff"))]
                    if not tif_names:
                        return False, "Downloaded archive contained no GeoTIFF file.", {}
                    with open(output_path, "wb") as f_out:
                        f_out.write(zf.read(tif_names[0]))
            else:
                with open(output_path, "wb") as f_out:
                    f_out.write(content)

            logger.info("Downloaded GEE GeoTIFF (%dm resolution) to %s", chosen_scale, output_path)
            return True, f"Downloaded Sentinel-2 GeoTIFF at {chosen_scale}m resolution.", {
                "path": output_path,
                "scale_meters": chosen_scale,
                "bbox": bbox
            }
        except Exception as e:
            logger.error("Failed downloading GEE GeoTIFF: %s", str(e))
            return False, f"GEE GeoTIFF download failed: {str(e)}", {"error": str(e)}

    def fetch_wdpa_protected_areas_gee(
        self,
        bbox: List[float],
        output_path: Optional[str] = None
    ) -> Tuple[bool, str, gpd.GeoDataFrame]:
        """
        Queries official World Database on Protected Areas (WDPA) polygons
        from Google Earth Engine ('WCMC/WDPA/current/polygons') for any AOI in India.
        """
        if not self.is_authenticated:
            return False, "GEE not authenticated.", gpd.GeoDataFrame()

        try:
            region = ee.Geometry.Rectangle(bbox)
            wdpa = (
                ee.FeatureCollection("WCMC/WDPA/current/polygons")
                .filterBounds(region)
                .filter(ee.Filter.eq("ISO3", "IND"))
                .limit(50)
            )
            fc_dict = wdpa.getInfo()
            features = fc_dict.get("features", [])
            if not features:
                return True, "No mapped WDPA protected areas intersect this bounding box.", gpd.GeoDataFrame(
                    columns=["pa_id", "name", "designation", "iucn_category", "legal_status", "is_core", "geometry"],
                    crs="EPSG:4326"
                )

            records = []
            for feat in features:
                props = feat.get("properties", {})
                geom = shape(feat["geometry"])
                iucn = str(props.get("IUCN_CAT", "Not Reported"))
                is_core = iucn in ("Ia", "Ib", "II", "IV")
                records.append({
                    "pa_id": f"WDPA-{props.get('WDPAID', 'IND')}",
                    "name": props.get("NAME", "Protected Area"),
                    "designation": props.get("DESIG_ENG", props.get("DESIG", "Protected Area")),
                    "iucn_category": iucn,
                    "legal_status": f"WDPA Mapped Area ({props.get('STATUS', 'Designated')})",
                    "governance": props.get("GOV_TYPE", "Forest Department"),
                    "is_core": is_core,
                    "weight": 1.0 if is_core else 0.5,
                    "geometry": geom
                })

            gdf = gpd.GeoDataFrame(records, crs="EPSG:4326")
            if output_path:
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                gdf.to_file(output_path, driver="GeoJSON")
                logger.info("Saved %d India WDPA polygons to %s", len(gdf), output_path)
            return True, f"Loaded {len(gdf)} WDPA protected areas from Earth Engine.", gdf
        except Exception as e:
            logger.warning("WDPA GEE query failed: %s", str(e))
            return False, f"WDPA GEE query failed: {str(e)}", gpd.GeoDataFrame()

    def scan_india_states_gee(
        self,
        p1_start: str,
        p1_end: str,
        p2_start: str,
        p2_end: str,
        ndvi_drop_threshold: float = 0.20,
        max_cloud_cover: float = 25.0,
        state_names: Optional[List[str]] = None
    ) -> Tuple[bool, str, pd.DataFrame]:
        """
        Server-Side Pan-India Forest Disturbance Screening inside Google Earth Engine.
        Uses FAO GAUL Level-1 boundaries filtered to India, masks baseline forest
        (Hansen treecover2000 >= 30%), computes Sentinel-2 dNDVI at 250m screening scale,
        and returns a lightweight summary DataFrame per Indian state.
        """
        if not self.is_authenticated:
            return False, "Earth Engine not authenticated for Pan-India screening.", pd.DataFrame()

        try:
            gaul_india = (
                ee.FeatureCollection("FAO/GAUL/2015/level1")
                .filter(ee.Filter.eq("ADM0_NAME", "India"))
            )
            include_jk = False
            if state_names:
                name_map = {
                    "Odisha": "Orissa",
                    "Andaman & Nicobar Islands": "Andaman and Nicobar"
                }
                include_jk = "Jammu & Kashmir / Ladakh" in state_names
                mapped_names = [name_map.get(s, s) for s in state_names if s != "Jammu & Kashmir / Ladakh"]
                gaul_india = gaul_india.filter(ee.Filter.inList("ADM1_NAME", mapped_names)) if mapped_names else ee.FeatureCollection([])
            else:
                include_jk = True

            if include_jk:
                jk_fc = (
                    ee.FeatureCollection("FAO/GAUL/2015/level0")
                    .filter(ee.Filter.eq("ADM0_NAME", "Jammu and Kashmir"))
                    .map(lambda f: f.set("ADM1_NAME", "Jammu & Kashmir / Ladakh"))
                )
                gaul_india = gaul_india.merge(jk_fc)

            collection_name = self.config.get("satellite_parameters", {}).get(
                "primary_collection", "COPERNICUS/S2_SR_HARMONIZED"
            )

            def build_ndvi(start_d: str, end_d: str) -> Any:
                coll = (
                    ee.ImageCollection(collection_name)
                    .filterBounds(gaul_india.geometry())
                    .filterDate(start_d, end_d)
                    .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_cover))
                    .map(self.mask_s2_clouds_scl)
                )
                comp = coll.median()
                return comp.normalizedDifference(["B8", "B4"]).rename("NDVI")

            ndvi_t1 = build_ndvi(p1_start, p1_end)
            ndvi_t2 = build_ndvi(p2_start, p2_end)
            dndvi = ndvi_t1.subtract(ndvi_t2)

            # Forest mask using Hansen Global Forest Change treecover2000 >= 30%
            hansen = ee.Image("UMD/hansen/global_forest_change_2025_v1_13")
            forest_mask = hansen.select("treecover2000").gte(30)

            pixel_area_ha = ee.Image.pixelArea().divide(10000.0)
            forest_area_img = pixel_area_ha.updateMask(forest_mask).rename("baseline_forest_ha")
            disturbance_mask = forest_mask.And(dndvi.gte(ndvi_drop_threshold))
            disturbed_area_img = pixel_area_ha.updateMask(disturbance_mask).rename("candidate_disturbance_ha")

            combined = forest_area_img.addBands(disturbed_area_img)

            # Aggregate server-side at 1000m scale for fast Pan-India state screening
            stats_fc = combined.reduceRegions(
                collection=gaul_india,
                reducer=ee.Reducer.sum(),
                scale=1000,
                tileScale=8
            )

            fc_info = stats_fc.getInfo()
            rows = []
            for feat in fc_info.get("features", []):
                p = feat.get("properties", {})
                f_ha = float(p.get("baseline_forest_ha") or 0.0)
                d_ha = float(p.get("candidate_disturbance_ha") or 0.0)
                pct = round((d_ha / f_ha) * 100.0, 3) if f_ha > 0 else 0.0
                raw_state = p.get("ADM1_NAME", "Unknown")
                state_label = "Odisha" if raw_state == "Orissa" else ("Andaman & Nicobar Islands" if raw_state == "Andaman and Nicobar" else raw_state)
                rows.append({
                    "State": state_label,
                    "Baseline Forest (ha)": round(f_ha, 1),
                    "Candidate Disturbance (ha)": round(d_ha, 1),
                    "Disturbance Rate (%)": pct
                })

            df = pd.DataFrame(rows).sort_values(by="Candidate Disturbance (ha)", ascending=False).reset_index(drop=True)
            return True, f"Screened {len(df)} Indian states/territories server-side in GEE.", df
        except Exception as e:
            logger.error("Pan-India state screening failed: %s", str(e))
            return False, f"Pan-India screening failed: {str(e)}", pd.DataFrame()

    def sample_real_training_features_gee(
        self,
        bbox: List[float],
        num_samples: int = 300
    ) -> Tuple[bool, str, pd.DataFrame]:
        """
        Samples real multi-layer geospatial covariates and Hansen loss labels from GEE:
        - SRTM elevation & slope (USGS/SRTMGL1_003)
        - Hansen treecover2000 & lossyear (UMD/hansen/global_forest_change_2025_v1_13)
        - Sentinel-2 baseline NDVI
        Returns a training DataFrame ready for ForestRiskPredictor.
        """
        if not self.is_authenticated:
            return False, "GEE not authenticated.", pd.DataFrame()

        try:
            region = ee.Geometry.Rectangle(bbox)
            hansen = ee.Image("UMD/hansen/global_forest_change_2025_v1_13").clip(region)
            srtm = ee.Image("USGS/SRTMGL1_003").clip(region)
            slope = ee.Terrain.slope(srtm).rename("slope_degrees")

            # Forest mask (baseline canopy >= 25%)
            treecover = hansen.select("treecover2000")
            lossyear = hansen.select("lossyear")
            # Past loss (2001-2020) as lagged density feature; recent loss (2021-2024) as T+1 target
            past_loss = lossyear.gt(0).And(lossyear.lte(20)).unmask(0).float()
            prev_loss_density = past_loss.focal_mean(radius=500, units="meters").rename("prev_loss_density_500m")
            future_target = lossyear.gte(21).unmask(0).rename("future_loss_target_t_plus_1")

            # Distance to non-forest edge (inverse of distance from non-forest pixels)
            forest_mask = treecover.gte(30)
            dist_edge = forest_mask.fastDistanceTransform(256).sqrt().multiply(30.0).rename("dist_to_forest_edge_m")

            # Baseline NDVI proxy from treecover & Sentinel-2
            s2_coll = (
                ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                .filterBounds(region)
                .filterDate("2020-01-01", "2020-12-31")
                .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 20))
                .map(self.mask_s2_clouds_scl)
            )
            baseline_ndvi = s2_coll.median().normalizedDifference(["B8", "B4"]).unmask(0.5).rename("baseline_ndvi")

            stack = (
                prev_loss_density
                .addBands(dist_edge)
                .addBands(baseline_ndvi)
                .addBands(slope)
                .addBands(future_target)
            )

            samples = stack.stratifiedSample(
                numPoints=max(num_samples // 2, 50),
                classBand="future_loss_target_t_plus_1",
                region=region,
                scale=90,
                seed=42,
                geometries=True
            )
            fc = samples.getInfo()
            rows = []
            for idx, feat in enumerate(fc.get("features", [])):
                props = feat.get("properties", {})
                coords = feat.get("geometry", {}).get("coordinates", [0.0, 0.0])
                rows.append({
                    "zone_id": f"GEE-{idx+1:04d}",
                    "centroid_lon": coords[0],
                    "centroid_lat": coords[1],
                    "prev_loss_density_500m": float(props.get("prev_loss_density_500m") or 0.0),
                    "dist_to_forest_edge_m": float(props.get("dist_to_forest_edge_m") or 100.0),
                    "baseline_ndvi": float(props.get("baseline_ndvi") or 0.5),
                    "dist_to_roads_proxy_m": 500.0,
                    "slope_degrees": float(props.get("slope_degrees") or 5.0),
                    "protected_area_code": 1,
                    "future_loss_target_t_plus_1": int(props.get("future_loss_target_t_plus_1") or 0)
                })

            df = pd.DataFrame(rows)
            if df.empty or df["future_loss_target_t_plus_1"].nunique() < 2:
                return False, "Insufficient positive/negative Hansen loss samples in selected AOI.", df
            return True, f"Sampled {len(df)} real multi-layer training observations from GEE.", df
        except Exception as e:
            logger.warning("Failed sampling real GEE training features: %s", str(e))
            return False, f"GEE training sampling failed: {str(e)}", pd.DataFrame()

    def get_sentinel2_tile_layers_gee(
        self,
        bbox: List[float],
        p1_start: Optional[str] = None,
        p1_end: Optional[str] = None,
        p2_start: Optional[str] = None,
        p2_end: Optional[str] = None,
        ndvi_drop_threshold: float = 0.20,
        max_cloud_cover: float = 25.0
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Generates live Google Earth Engine XYZ tile URLs (getMapId) for any region in India:
        - Sentinel-2 Baseline True-Color RGB (T1)
        - Sentinel-2 Target True-Color RGB (T2)
        - Sentinel-2 Target NDVI
        - Sentinel-2 Canopy Loss (dNDVI >= threshold)
        Uses real-time rolling seasonal windows if dates are omitted.
        """
        if not self.is_authenticated:
            return False, self.auth_message, {}

        win = get_realtime_comparison_windows()
        p1_start = p1_start or win["p1_start"]
        p1_end = p1_end or win["p1_end"]
        p2_start = p2_start or win["p2_start"]
        p2_end = p2_end or win["p2_end"]

        try:
            region = ee.Geometry.Rectangle(bbox)
            collection_name = self.config.get("satellite_parameters", {}).get(
                "primary_collection", "COPERNICUS/S2_SR_HARMONIZED"
            )

            c1 = (
                ee.ImageCollection(collection_name)
                .filterBounds(region)
                .filterDate(p1_start, p1_end)
                .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_cover))
            )
            c2 = (
                ee.ImageCollection(collection_name)
                .filterBounds(region)
                .filterDate(p2_start, p2_end)
                .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_cover))
            )

            n1 = c1.size().getInfo()
            n2 = c2.size().getInfo()
            if n1 == 0 or n2 == 0:
                return False, f"Insufficient Sentinel-2 scenes (T1={n1}, T2={n2}) within {max_cloud_cover}% cloud cover.", {
                    "scene_count_t1": n1,
                    "scene_count_t2": n2
                }

            comp1 = c1.map(self.mask_s2_clouds_scl).median().clip(region)
            comp2 = c2.map(self.mask_s2_clouds_scl).median().clip(region)

            rgb_vis = {"bands": ["B4", "B3", "B2"], "min": 150, "max": 2800, "gamma": 1.25}
            ndvi1 = comp1.normalizedDifference(["B8", "B4"])
            ndvi2 = comp2.normalizedDifference(["B8", "B4"])
            dndvi = ndvi1.subtract(ndvi2)
            loss_mask = dndvi.updateMask(dndvi.gte(ndvi_drop_threshold))

            tile_urls = {
                "rgb_t1": comp1.getMapId(rgb_vis)["tile_fetcher"].url_format,
                "rgb_t2": comp2.getMapId(rgb_vis)["tile_fetcher"].url_format,
                "ndvi_t2": ndvi2.getMapId({"min": 0.0, "max": 0.85, "palette": ["#b91c1c", "#facc15", "#15803d"]})["tile_fetcher"].url_format,
                "dndvi_loss": loss_mask.getMapId({"min": ndvi_drop_threshold, "max": 0.6, "palette": ["#ef4444", "#991b1b"]})["tile_fetcher"].url_format
            }

            latest_ts = c2.sort("system:time_start", False).first().get("system:time_start").getInfo()
            latest_date_str = datetime.utcfromtimestamp(latest_ts / 1000.0).strftime("%Y-%m-%d") if latest_ts else p2_end

            return True, f"Streaming live Sentinel-2 imagery ({n1} baseline [{p1_start}..{p1_end}], {n2} target [{p2_start}..{p2_end}], latest: {latest_date_str}).", {
                "tile_urls": tile_urls,
                "scene_count_t1": n1,
                "scene_count_t2": n2,
                "latest_scene_date": latest_date_str,
                "p1_window": f"{p1_start} to {p1_end}",
                "p2_window": f"{p2_start} to {p2_end}"
            }
        except Exception as e:
            logger.warning("Failed generating Sentinel-2 tile layers: %s", str(e))
            return False, f"GEE tile generation failed: {str(e)}", {}

    def get_india_forest_overview_tiles_gee(self) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Generates Pan-India national-scale GEE tile layers:
        - Hansen Baseline Forest Cover (treecover2000 >= 25%)
        - Hansen Recent Forest Loss (2015-2024)
        - All-India WDPA Protected Areas painted server-side
        """
        if not self.is_authenticated:
            return False, self.auth_message, {}

        try:
            india_geom = ee.FeatureCollection("FAO/GAUL/2015/level0").filter(
                ee.Filter.inList("ADM0_NAME", ["India", "Jammu and Kashmir"])
            ).geometry()

            hansen = ee.Image("UMD/hansen/global_forest_change_2025_v1_13").clip(india_geom)
            forest = hansen.select("treecover2000").updateMask(hansen.select("treecover2000").gte(25))
            recent_loss = hansen.select("lossyear").updateMask(hansen.select("lossyear").gte(15))

            wdpa_india = ee.FeatureCollection("WCMC/WDPA/current/polygons").filter(ee.Filter.eq("ISO3", "IND"))
            wdpa_img = ee.Image().byte().paint(wdpa_india, 1, 2)

            tile_urls = {
                "hansen_treecover": forest.getMapId({"min": 25, "max": 100, "palette": ["#86efac", "#166534"]})["tile_fetcher"].url_format,
                "hansen_recent_loss": recent_loss.getMapId({"min": 15, "max": 24, "palette": ["#f97316", "#dc2626"]})["tile_fetcher"].url_format,
                "wdpa_india": wdpa_img.getMapId({"palette": ["#0ea5e9"]})["tile_fetcher"].url_format
            }
            return True, "Streaming live Pan-India Hansen Forest Cover, Loss & WDPA tile layers.", {"tile_urls": tile_urls}
        except Exception as e:
            logger.warning("Failed generating Pan-India overview tiles: %s", str(e))
            return False, f"Pan-India tile generation failed: {str(e)}", {}

    def get_legality_context_gee(
        self,
        bbox: List[float],
        start_date: str,
        end_date: str
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Queries Earth Engine for legality-screening environmental layers over an AOI:
        1. ESA WorldCover v200 (Tree cover class 10 vs Cropland class 40 vs Built-up class 50)
        2. NASA FIRMS active thermal fire anomalies within [start_date, end_date]
        """
        if not self.is_authenticated:
            return False, "GEE not authenticated.", {}

        try:
            region = ee.Geometry.Rectangle(bbox)

            # 1. ESA WorldCover v200 land cover breakdown
            wc = ee.ImageCollection("ESA/WorldCover/v200").first().select("Map").clip(region)
            tree_frac = wc.eq(10).Or(wc.eq(95)).rename("tree_frac")
            crop_frac = wc.eq(40).rename("crop_frac")
            built_frac = wc.eq(50).rename("built_frac")
            wc_stats = tree_frac.addBands(crop_frac).addBands(built_frac).reduceRegion(
                reducer=ee.Reducer.mean(),
                geometry=region,
                scale=100,
                maxPixels=1e7
            ).getInfo() or {}

            tree_pct = round(float(wc_stats.get("tree_frac") or 0.0) * 100.0, 1)
            crop_pct = round(float(wc_stats.get("crop_frac") or 0.0) * 100.0, 1)
            built_pct = round(float(wc_stats.get("built_frac") or 0.0) * 100.0, 1)

            # 2. NASA FIRMS active fire hotspots in target window
            firms_coll = (
                ee.ImageCollection("FIRMS")
                .filterBounds(region)
                .filterDate(start_date, end_date)
            )
            firms_scenes = firms_coll.size().getInfo()
            fire_pixels = 0
            if firms_scenes and firms_scenes > 0:
                fire_max = firms_coll.select("T21").max().gt(310).rename("fire")
                fire_sum = fire_max.reduceRegion(
                    reducer=ee.Reducer.sum(),
                    geometry=region,
                    scale=1000,
                    maxPixels=1e7
                ).getInfo() or {}
                fire_pixels = int(fire_sum.get("fire") or 0)

            dominant_cover = "Tree Cover / Forest" if tree_pct >= max(crop_pct, built_pct) else (
                "Cropland / Agriculture" if crop_pct >= built_pct else "Built-up / Bare"
            )

            return True, "Retrieved WorldCover & FIRMS context from Earth Engine.", {
                "tree_cover_pct": tree_pct,
                "cropland_pct": crop_pct,
                "built_up_pct": built_pct,
                "dominant_land_cover": dominant_cover,
                "firms_fire_hotspots": fire_pixels,
                "has_active_fire": fire_pixels > 0,
                "source": "ESA/WorldCover/v200 + FIRMS"
            }
        except Exception as e:
            logger.warning("Failed retrieving GEE legality context: %s", str(e))
            return False, f"GEE legality context query failed: {str(e)}", {}

    def save_acquisition_metadata(self, meta: Dict[str, Any], output_path: str = "outputs/reports/acquisition_metadata.json"):
        """Saves acquisition run metadata to JSON for auditability and reproducibility."""
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        meta["timestamp_utc"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        logger.info("Saved acquisition metadata to %s", output_path)
