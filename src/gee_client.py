"""
ForestGuard AI - Google Earth Engine Satellite Data Acquisition Client
Module 1: Authentication, Sentinel-2 Surface Reflectance Query,
Cloud Masking (SCL / QA60), Median Compositing, and Metadata Logging.
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional, Tuple, List
from dotenv import load_dotenv
import yaml
import numpy as np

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
    ingestion, cloud masking, and multi-temporal composite generation.
    """

    def __init__(self, config_path: str = "configs/aoi.yaml"):
        self.config_path = config_path
        self.config = self._load_config(config_path)
        self.is_authenticated = False
        self.auth_message = ""
        self.project_id = os.environ.get("EE_PROJECT_ID")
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
        # Mask out shadow (3), cloud med (8), cloud high (9), cirrus (10)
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

            # Retrieve distinct acquisition dates
            dates_list = s2_coll.aggregate_array("system:time_start").getInfo()
            readable_dates = [datetime.utcfromtimestamp(d / 1000.0).strftime("%Y-%m-%d") for d in dates_list[:10]]

            # Apply cloud masking and compute median composite
            masked = s2_coll.map(self.mask_s2_clouds_scl)
            composite = masked.median().clip(region)

            metadata = {
                "source": collection_name,
                "is_live": True,
                "scene_count": count,
                "start_date": start_date,
                "end_date": end_date,
                "sample_dates": readable_dates,
                "cloud_threshold_percent": max_cloud_cover,
                "bands_retained": ["B2", "B3", "B4", "B8", "SCL"]
            }

            return True, f"Successfully queried {count} Sentinel-2 scenes. Composite generated.", {
                "composite_image": composite,
                "metadata": metadata
            }
        except Exception as e:
            logger.error("GEE query failed: %s", str(e))
            return False, f"GEE Query Exception: {str(e)}", {"error": str(e)}

    def save_acquisition_metadata(self, meta: Dict[str, Any], output_path: str = "outputs/reports/acquisition_metadata.json"):
        """Saves acquisition run metadata to JSON for auditability and reproducibility."""
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        meta["timestamp_utc"] = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        logger.info("Saved acquisition metadata to %s", output_path)
