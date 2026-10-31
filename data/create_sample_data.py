"""
ForestWatch AI - Sample Demonstration Data Generator
Generates deterministic, offline demonstration datasets:
1. Standard RGB images (earlier & later with synthetic canopy clearance patches).
2. Georeferenced 4-band GeoTIFFs (Red, Green, Blue, NIR) with valid CRS for Melghat Forest, Maharashtra.
"""

import os
import json
from typing import Tuple
import numpy as np
from PIL import Image

try:
    import rasterio
    from rasterio.transform import from_origin
    HAS_RASTERIO = True
except ImportError:
    HAS_RASTERIO = False


def generate_synthetic_forest(width: int = 512, height: int = 512, seed: int = 42) -> np.ndarray:
    """Generates a realistic synthetic dense forest canopy texture."""
    np.random.seed(seed)
    
    # Base forest green: R=34, G=110, B=48
    base_r = np.ones((height, width), dtype=np.float32) * 34.0
    base_g = np.ones((height, width), dtype=np.float32) * 110.0
    base_b = np.ones((height, width), dtype=np.float32) * 48.0

    # Multi-scale texture noise
    noise1 = np.random.normal(0, 15, (height, width))
    noise2 = np.random.normal(0, 8, (height, width))
    
    # Simple spatial smoothing
    from scipy.ndimage import gaussian_filter
    smoothed_canopy = gaussian_filter(noise1, sigma=3.0) + gaussian_filter(noise2, sigma=1.0)

    r = np.clip(base_r + smoothed_canopy * 0.5, 15, 70)
    g = np.clip(base_g + smoothed_canopy * 1.2, 70, 160)
    b = np.clip(base_b + smoothed_canopy * 0.6, 25, 80)

    # Add a winding river/stream (dark blue/gray)
    y_coords, x_coords = np.mgrid[0:height, 0:width]
    river_path = 200 + 40 * np.sin(y_coords / 60.0) + 15 * np.cos(y_coords / 25.0)
    river_mask = np.abs(x_coords - river_path) < 7

    r[river_mask] = 25
    g[river_mask] = 45
    b[river_mask] = 70

    rgb = np.stack([r, g, b], axis=-1).astype(np.uint8)
    return rgb


def add_synthetic_clearings(rgb_forest: np.ndarray, seed: int = 99) -> Tuple[np.ndarray, np.ndarray]:
    """
    Adds simulated clearing patches (deforestation simulation) showing exposed soil / dry ground.
    Returns (modified_rgb, ground_truth_mask).
    """
    np.random.seed(seed)
    height, width, _ = rgb_forest.shape
    cleared = rgb_forest.copy()
    gt_mask = np.zeros((height, width), dtype=bool)

    y_coords, x_coords = np.mgrid[0:height, 0:width]

    # Patch 1: Irregular illegal logging block in upper right
    patch1 = ((x_coords - 360)**2 / (65**2) + (y_coords - 140)**2 / (45**2)) < 1.0
    
    # Patch 2: Clearing along road/river in center-left
    patch2 = ((x_coords - 130)**2 / (50**2) + (y_coords - 320)**2 / (75**2)) < 1.0

    # Patch 3: Small access corridor / trail
    corridor = (x_coords > 300) & (x_coords < 312) & (y_coords > 140) & (y_coords < 340)

    combined_mask = patch1 | patch2 | corridor
    gt_mask[combined_mask] = True

    # Soil color: brownish dry earth (R=165, G=125, B=85) + texture
    soil_noise = np.random.normal(0, 10, (height, width))
    cleared[combined_mask, 0] = np.clip(165 + soil_noise[combined_mask], 130, 200).astype(np.uint8)
    cleared[combined_mask, 1] = np.clip(125 + soil_noise[combined_mask] * 0.8, 95, 160).astype(np.uint8)
    cleared[combined_mask, 2] = np.clip(85 + soil_noise[combined_mask] * 0.6, 60, 120).astype(np.uint8)

    return cleared, gt_mask


def generate_all_samples():
    """Generates all demonstration files into data/samples."""
    samples_dir = "data/samples"
    os.makedirs(samples_dir, exist_ok=True)

    # 1. Generate RGB synthetic pair
    print("Generating synthetic RGB pair...")
    rgb_early = generate_synthetic_forest(512, 512, seed=42)
    rgb_late, gt_mask = add_synthetic_clearings(rgb_early, seed=99)

    early_path = os.path.join(samples_dir, "demo_forest_2023_early.png")
    late_path = os.path.join(samples_dir, "demo_forest_2024_late.png")
    mask_path = os.path.join(samples_dir, "demo_ground_truth_mask.png")

    Image.fromarray(rgb_early).save(early_path)
    Image.fromarray(rgb_late).save(late_path)
    Image.fromarray((gt_mask * 255).astype(np.uint8)).save(mask_path)
    print(f"Saved RGB samples to {samples_dir}")

    # 2. Generate Georeferenced Multispectral 4-band GeoTIFFs (if rasterio available)
    if HAS_RASTERIO:
        print("Generating Georeferenced 4-band Sentinel-2 demonstration GeoTIFFs...")
        # Sentinel-2 bands: Band 1=Red, Band 2=Green, Band 3=Blue, Band 4=NIR
        # High NIR for vegetation: ~180-230, Low NIR for bare soil: ~40-70
        height, width = 512, 512
        
        # Earlier multispectral
        ms_early = np.zeros((4, height, width), dtype=np.uint8)
        ms_early[0] = rgb_early[:, :, 0]  # Red
        ms_early[1] = rgb_early[:, :, 1]  # Green
        ms_early[2] = rgb_early[:, :, 2]  # Blue
        # NIR: High on forest canopy (~200), low on river (~30)
        nir_early = np.ones((height, width), dtype=np.float32) * 200.0
        river_mask = (rgb_early[:, :, 2] > 60) & (rgb_early[:, :, 0] < 30)
        nir_early[river_mask] = 30.0
        ms_early[3] = np.clip(nir_early + np.random.normal(0, 10, (height, width)), 10, 255).astype(np.uint8)

        # Later multispectral
        ms_late = np.zeros((4, height, width), dtype=np.uint8)
        ms_late[0] = rgb_late[:, :, 0]   # Red
        ms_late[1] = rgb_late[:, :, 1]   # Green
        ms_late[2] = rgb_late[:, :, 2]   # Blue
        # NIR: Cleared patches drop severely in NIR (~45)
        nir_late = nir_early.copy()
        nir_late[gt_mask] = 45.0  # Canopy loss
        ms_late[3] = np.clip(nir_late + np.random.normal(0, 10, (height, width)), 10, 255).astype(np.uint8)

        # Georeferencing: Melghat Tiger Reserve, Amravati District, Maharashtra, India
        # Center: ~21.45N, 77.20E. 512 pixels at 10m resolution = ~5.12 km x 5.12 km
        # In UTM Zone 43N (EPSG:32643), or WGS84 (EPSG:4326)
        # Using EPSG:4326:
        # 10m in degrees is ~0.00009 deg
        pixel_size_deg = 0.00009
        west = 77.1800
        north = 21.4700
        transform = from_origin(west, north, pixel_size_deg, pixel_size_deg)

        early_tif = os.path.join(samples_dir, "demo_sentinel2_2023_melghat.tif")
        late_tif = os.path.join(samples_dir, "demo_sentinel2_2024_melghat.tif")

        for path, data in [(early_tif, ms_early), (late_tif, ms_late)]:
            with rasterio.open(
                path,
                "w",
                driver="GTiff",
                height=height,
                width=width,
                count=4,
                dtype=rasterio.uint8,
                crs="EPSG:4326",
                transform=transform,
                nodata=0
            ) as dst:
                dst.write(data)

        print("Saved GeoTIFF samples successfully.")

    # 3. Create datasets.json catalog
    catalog = {
        "datasets": [
            {
                "id": "melghat_geotiff_demo",
                "name": "Melghat Tiger Reserve, Maharashtra (Georeferenced Sentinel-2)",
                "region": "Melghat Tiger Reserve, Maharashtra, India",
                "date_earlier": "2023-03-15",
                "date_later": "2024-03-20",
                "earlier_file": "demo_sentinel2_2023_melghat.tif" if HAS_RASTERIO else "demo_forest_2023_early.png",
                "later_file": "demo_sentinel2_2024_melghat.tif" if HAS_RASTERIO else "demo_forest_2024_late.png",
                "format": "GeoTIFF (4-band: R, G, B, NIR)" if HAS_RASTERIO else "PNG (RGB)",
                "crs": "EPSG:4326 (WGS84)" if HAS_RASTERIO else "None",
                "resolution": "10 meters/pixel (Sentinel-2 compatible)",
                "is_georeferenced": HAS_RASTERIO,
                "coordinates": {"lat": 21.4500, "lon": 77.2000},
                "is_synthetic": True,
                "description": "Synthetic demonstration dataset modeling selective forest canopy clearing in Melghat Forest, Maharashtra."
            },
            {
                "id": "synthetic_rgb_demo",
                "name": "Standard RGB Forest Canopy Pair (Non-Georeferenced)",
                "region": "Demonstration Forest Sector B-4",
                "date_earlier": "2023-05-10",
                "date_later": "2024-05-12",
                "earlier_file": "demo_forest_2023_early.png",
                "later_file": "demo_forest_2024_late.png",
                "format": "PNG (3-band RGB)",
                "crs": "None",
                "resolution": "Uncalibrated raster pixels",
                "is_georeferenced": False,
                "coordinates": {"lat": 21.4500, "lon": 77.2000},
                "is_synthetic": True,
                "description": "Standard RGB comparison demonstrating visual difference detection without geospatial metadata."
            }
        ]
    }

    with open(os.path.join(samples_dir, "datasets.json"), "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=2)

    print("Datasets index written successfully.")


if __name__ == "__main__":
    generate_all_samples()
