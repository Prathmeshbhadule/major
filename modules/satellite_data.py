"""
ForestWatch AI - Satellite Data Acquisition Module
Handles image ingestion, metadata validation, sample dataset loading,
and optional Sentinel-2 Google Earth Engine integration with graceful fallback.
"""

import os
import io
import json
import logging
from typing import Dict, Any, Optional, Tuple, List
from dotenv import load_dotenv
import numpy as np

load_dotenv()
from PIL import Image

from modules.image_processing import validate_image_file, load_image_as_array

logger = logging.getLogger("ForestWatch.SatelliteData")

# Check if earthengine-api is installed
try:
    import ee
    HAS_GEE_PACKAGE = True
except ImportError:
    HAS_GEE_PACKAGE = False


def _read_st_secret(key: str) -> Any:
    """Safely reads an optional key from Streamlit secrets without failing outside Streamlit."""
    try:
        import streamlit as st
        if hasattr(st, "secrets") and key in st.secrets:
            return st.secrets[key]
    except Exception:
        return None
    return None


def initialize_gee_safely(project_override: Optional[str] = None) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Checks for explicit GEE credentials (Service Account JSON/file or local user OAuth file)
    before calling ee.Initialize() so cloud containers without credentials never hang probing
    instance metadata servers.
    """
    if not HAS_GEE_PACKAGE:
        return False, "The 'earthengine-api' package is not installed.", {
            "installed": False,
            "authenticated": False
        }

    ee_project = (
        os.environ.get("EE_PROJECT_ID")
        or _read_st_secret("EE_PROJECT_ID")
        or project_override
        or os.environ.get("GOOGLE_CLOUD_PROJECT")
    )
    service_account = os.environ.get("EE_SERVICE_ACCOUNT") or _read_st_secret("EE_SERVICE_ACCOUNT")
    key_file = os.environ.get("EE_PRIVATE_KEY_FILE") or _read_st_secret("EE_PRIVATE_KEY_FILE")
    key_json = os.environ.get("EE_PRIVATE_KEY_JSON") or _read_st_secret("EE_PRIVATE_KEY_JSON")

    gee_sa_secret = _read_st_secret("gee_service_account")
    if gee_sa_secret and not key_json:
        try:
            sa_dict = dict(gee_sa_secret)
            service_account = service_account or sa_dict.get("client_email")
            key_json = json.dumps(sa_dict)
        except Exception:
            pass

    try:
        if service_account and key_json:
            key_str = key_json if isinstance(key_json, str) else json.dumps(dict(key_json))
            credentials = ee.ServiceAccountCredentials(service_account, key_data=key_str)
            ee.Initialize(credentials, project=ee_project) if ee_project else ee.Initialize(credentials)
            return True, "Google Earth Engine authenticated via Service Account.", {
                "installed": True,
                "authenticated": True,
                "auth_method": "Service Account (JSON)",
                "project": ee_project or "default"
            }

        if service_account and key_file and os.path.exists(key_file):
            credentials = ee.ServiceAccountCredentials(service_account, key_file)
            ee.Initialize(credentials, project=ee_project) if ee_project else ee.Initialize(credentials)
            return True, "Google Earth Engine authenticated via Service Account.", {
                "installed": True,
                "authenticated": True,
                "auth_method": "Service Account",
                "project": ee_project or "default"
            }

        cred_path = ""
        try:
            cred_path = ee.oauth.get_credentials_path()
        except Exception:
            cred_path = os.path.expanduser("~/.config/earthengine/credentials")

        gac_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        has_user_creds = bool(cred_path and os.path.exists(cred_path))
        has_gac = bool(gac_path and os.path.exists(gac_path))

        if not has_user_creds and not has_gac:
            return False, (
                "Google Earth Engine credentials are not configured on this environment. "
                "Running in OFFLINE / DEMO MODE (Local Upload & Bundled Reference Datasets remain active). "
                "To enable live GEE in Streamlit Cloud, configure EE_PROJECT_ID, EE_SERVICE_ACCOUNT, and EE_PRIVATE_KEY_JSON in App Secrets."
            ), {
                "installed": True,
                "authenticated": False,
                "auth_method": "None"
            }

        ee.Initialize(project=ee_project) if ee_project else ee.Initialize()
        return True, f"Google Earth Engine initialized with user credentials (Project: {ee_project or 'default'}).", {
            "installed": True,
            "authenticated": True,
            "auth_method": "User Credentials",
            "project": ee_project or "default"
        }
    except Exception as e:
        logger.info("GEE not authenticated: %s", str(e))
        return False, (
            f"Google Earth Engine is not authenticated ({str(e)}). "
            "Running in DEMO / MANUAL UPLOAD MODE. "
            "To connect live Sentinel-2 data, configure EE_PROJECT_ID and GEE credentials."
        ), {
            "installed": True,
            "authenticated": False,
            "error": str(e)
        }


def check_gee_status() -> Tuple[bool, str, Dict[str, Any]]:
    """
    Checks if Google Earth Engine (GEE) Python API is available and initialized.
    Returns:
        (is_ready, status_message, config_details)
    """
    return initialize_gee_safely()


def get_image_file_summary(file_or_path: Any, filename: str = "Uploaded Image") -> Dict[str, Any]:
    """
    Extracts readable summary of an image file for UI presentation.
    """
    is_valid, msg, meta = validate_image_file(file_or_path)
    file_size_kb = 0
    if isinstance(file_or_path, str) and os.path.exists(file_or_path):
        file_size_kb = round(os.path.getsize(file_or_path) / 1024.0, 1)
    elif hasattr(file_or_path, "size"):
        file_size_kb = round(file_or_path.size / 1024.0, 1)

    summary = {
        "filename": filename,
        "is_valid": is_valid,
        "status_message": msg,
        "file_size_kb": file_size_kb,
        "width": meta.get("width", 0),
        "height": meta.get("height", 0),
        "channels": meta.get("channels", 0),
        "format": meta.get("format", "Unknown"),
        "is_geotiff": meta.get("is_geotiff", False),
        "crs": meta.get("crs"),
        "bounds": meta.get("bounds"),
        "has_geospatial_metadata": bool(meta.get("is_geotiff") and meta.get("crs"))
    }
    return summary


def query_sentinel2_gee(
    bbox: List[float],
    start_date: str,
    end_date: str,
    max_cloud_percentage: float = 20.0
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Queries Sentinel-2 surface reflectance composite via Google Earth Engine if authenticated.
    bbox format: [min_lon, min_lat, max_lon, max_lat]
    """
    is_ready, auth_msg, _ = check_gee_status()
    if not is_ready:
        return False, f"Live satellite acquisition unavailable: {auth_msg}", {}

    try:
        region = ee.Geometry.Rectangle(bbox)
        s2 = (
            ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(region)
            .filterDate(start_date, end_date)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_cloud_percentage))
        )

        count = s2.size().getInfo()
        if count == 0:
            return False, f"No Sentinel-2 imagery found within cloud threshold ({max_cloud_percentage}%) for specified dates.", {}

        # Median cloud-free composite
        composite = s2.median().clip(region)
        return True, f"Found {count} matching Sentinel-2 scenes. Median composite ready.", {
            "scene_count": count,
            "start_date": start_date,
            "end_date": end_date,
            "cloud_threshold": max_cloud_percentage,
            "satellite": "Sentinel-2 MSI (Level-2A Surface Reflectance)"
        }
    except Exception as e:
        logger.error("Failed Sentinel-2 query: %s", str(e))
        return False, f"GEE query error: {str(e)}", {}


def list_sample_datasets(samples_dir: str = "data/samples") -> List[Dict[str, Any]]:
    """
    Lists available pre-packaged demonstration datasets in data/samples.
    """
    datasets = []
    if not os.path.exists(samples_dir):
        return datasets

    index_path = os.path.join(samples_dir, "datasets.json")
    if os.path.exists(index_path):
        try:
            with open(index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("datasets", [])
        except Exception as e:
            logger.warning("Could not read samples index: %s", str(e))

    return datasets
