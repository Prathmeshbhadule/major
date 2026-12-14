"""
ForestGuard AI - Pan-India Geographical Regions & Dynamic CRS Utilities
Provides complete India-wide forest monitoring regions across all states & biomes
(from Jammu & Kashmir / Ladakh to Kanyakumari, Gujarat to Arunachal & Andaman-Nicobar),
India bounding bounds, and dynamic UTM zone / equal-area CRS selection.
"""

import datetime
from typing import Dict, Any, List, Tuple

# Complete bounding box of India including Andaman & Nicobar and J&K/Ladakh (WGS84)
INDIA_BOUNDS = [[6.5, 68.0], [37.5, 97.5]]
INDIA_CENTER = {"lat": 22.0, "lon": 82.0, "zoom": 4}

# Comprehensive Pan-India forest reserves & monitoring regions covering all Indian geographies
INDIA_FOREST_REGIONS: Dict[str, Dict[str, Any]] = {
    "All India Overview (National Scale)": {
        "lat": 22.0,
        "lon": 82.0,
        "zoom": 4,
        "bounds": [[6.5, 68.0], [37.5, 97.5]],
        "bbox": [68.0, 6.5, 97.5, 37.5],
        "state": "All India (28 States & 8 UTs)",
        "biome": "National Multi-Biome",
        "description": "Complete pan-India view from Himalayas (J&K/Ladakh) to Kanyakumari, Gujarat to Arunachal Pradesh & Andaman-Nicobar."
    },
    "Dachigam & Kishtwar, Jammu & Kashmir": {
        "lat": 34.1400,
        "lon": 75.0400,
        "zoom": 10,
        "bounds": [[34.05, 74.92], [34.23, 75.16]],
        "bbox": [74.92, 34.05, 75.16, 34.23],
        "state": "Jammu & Kashmir (Western Himalayas)",
        "biome": "Temperate Conifer & Alpine",
        "description": "Zabarwan mountain conifer, oak, and alpine pasture ecosystem."
    },
    "Great Himalayan National Park, Himachal Pradesh": {
        "lat": 31.7300,
        "lon": 77.5200,
        "zoom": 10,
        "bounds": [[31.63, 77.40], [31.83, 77.64]],
        "bbox": [77.40, 31.63, 77.64, 31.83],
        "state": "Himachal Pradesh (North India)",
        "biome": "Western Himalayan Broadleaf & Subalpine",
        "description": "UNESCO World Heritage temperate deodar and blue-pine forest."
    },
    "Corbett - Terai Arc, Uttarakhand": {
        "lat": 29.5300,
        "lon": 78.7700,
        "zoom": 11,
        "bounds": [[29.46, 78.70], [29.60, 78.84]],
        "bbox": [78.70, 29.46, 78.84, 29.60],
        "state": "Uttarakhand (Himalayan Foothills)",
        "biome": "Sub-Himalayan Sal & Chir Pine",
        "description": "Siwalik foothills and Ramganga river forest landscape."
    },
    "Ranthambore - Aravalli Corridor, Rajasthan": {
        "lat": 26.0173,
        "lon": 76.5026,
        "zoom": 11,
        "bounds": [[25.93, 76.40], [26.10, 76.60]],
        "bbox": [76.40, 25.93, 76.60, 26.10],
        "state": "Rajasthan (North-West India)",
        "biome": "Aravalli Dry Deciduous & Scrub",
        "description": "Vindhya-Aravalli junction dhok forest ecosystem."
    },
    "Gir National Park, Gujarat": {
        "lat": 21.1350,
        "lon": 70.7900,
        "zoom": 11,
        "bounds": [[21.07, 70.72], [21.20, 70.86]],
        "bbox": [70.72, 21.07, 70.86, 21.20],
        "state": "Gujarat (Western India)",
        "biome": "Dry Deciduous & Thorn Scrub",
        "description": "Saurashtra peninsula dry teak and acacia forest ecosystem."
    },
    "Melghat Tiger Reserve, Maharashtra": {
        "lat": 21.4500,
        "lon": 77.2000,
        "zoom": 12,
        "bounds": [[21.40, 77.15], [21.50, 77.25]],
        "bbox": [77.15, 21.40, 77.25, 21.50],
        "state": "Maharashtra (Central India)",
        "biome": "Tropical Dry Deciduous",
        "description": "Satpura mountain range teak and dry deciduous forest corridor in Amravati district."
    },
    "Tadoba Andhari Reserve, Maharashtra": {
        "lat": 20.2500,
        "lon": 79.3500,
        "zoom": 11,
        "bounds": [[20.18, 79.28], [20.32, 79.42]],
        "bbox": [79.28, 20.18, 79.42, 20.32],
        "state": "Maharashtra (Central India)",
        "biome": "Southern Tropical Dry Deciduous",
        "description": "Bamboo and teak forest reserve in Chandrapur district."
    },
    "Kanha - Satpura Corridor, Madhya Pradesh": {
        "lat": 22.3300,
        "lon": 80.6100,
        "zoom": 11,
        "bounds": [[22.26, 80.54], [22.40, 80.68]],
        "bbox": [80.54, 22.26, 80.68, 22.40],
        "state": "Madhya Pradesh (Central India)",
        "biome": "Moist Sal & Mixed Deciduous",
        "description": "Maikal hill range forest and meadow ecosystem."
    },
    "Indravati - Bastar Forest, Chhattisgarh": {
        "lat": 19.1200,
        "lon": 80.4500,
        "zoom": 10,
        "bounds": [[19.02, 80.34], [19.22, 80.56]],
        "bbox": [80.34, 19.02, 80.56, 19.22],
        "state": "Chhattisgarh (Central-East India)",
        "biome": "Central Indian Moist Mixed Deciduous",
        "description": "Bijapur-Bastar Sal and bamboo landscape along Indravati river."
    },
    "Palamau - Chota Nagpur Forest, Jharkhand": {
        "lat": 23.8500,
        "lon": 84.1900,
        "zoom": 11,
        "bounds": [[23.76, 84.08], [23.94, 84.30]],
        "bbox": [84.08, 23.76, 84.30, 23.94],
        "state": "Jharkhand (Eastern India)",
        "biome": "Northern Dry & Moist Sal",
        "description": "Chota Nagpur plateau Sal forest and Betla sanctuary belt."
    },
    "Similipal Biosphere Reserve, Odisha": {
        "lat": 21.8800,
        "lon": 86.3500,
        "zoom": 11,
        "bounds": [[21.81, 86.28], [21.95, 86.42]],
        "bbox": [86.28, 21.81, 86.42, 21.95],
        "state": "Odisha (Eastern Ghats / Deccan)",
        "biome": "Northern Tropical Moist Deciduous (Sal)",
        "description": "Dense Sal forest plateau in Mayurbhanj district."
    },
    "Sundarbans Mangrove Delta, West Bengal": {
        "lat": 21.9500,
        "lon": 88.8800,
        "zoom": 11,
        "bounds": [[21.88, 88.81], [22.02, 88.95]],
        "bbox": [88.81, 21.88, 88.95, 22.02],
        "state": "West Bengal (Coastal Delta)",
        "biome": "Tidal Mangrove Forest",
        "description": "Ganga-Brahmaputra tidal mangrove archipelago."
    },
    "Khangchendzonga Biosphere, Sikkim": {
        "lat": 27.6800,
        "lon": 88.3200,
        "zoom": 10,
        "bounds": [[27.58, 88.20], [27.78, 88.44]],
        "bbox": [88.20, 27.58, 88.44, 27.78],
        "state": "Sikkim (Eastern Himalayas)",
        "biome": "Subtropical to Alpine Eastern Himalayan",
        "description": "High-altitude Eastern Himalayan mixed broadleaf and conifer forest."
    },
    "Nokrek - Garo Hills, Meghalaya": {
        "lat": 25.4700,
        "lon": 90.3200,
        "zoom": 11,
        "bounds": [[25.39, 90.22], [25.55, 90.42]],
        "bbox": [90.22, 25.39, 90.42, 25.55],
        "state": "Meghalaya (Northeast India)",
        "biome": "Subtropical Moist Broadleaf",
        "description": "Garo Hills citrus gene sanctuary and subtropical evergreen belt."
    },
    "Kaziranga - Karbi Anglong, Assam": {
        "lat": 26.6200,
        "lon": 93.3600,
        "zoom": 11,
        "bounds": [[26.55, 93.28], [26.69, 93.44]],
        "bbox": [93.28, 26.55, 93.44, 26.69],
        "state": "Assam (Northeast India)",
        "biome": "Alluvial Floodplain & Tropical Semi-Evergreen",
        "description": "Brahmaputra valley floodplain grassland and Karbi Anglong hill forest edge."
    },
    "Namdapha Rainforest, Arunachal Pradesh": {
        "lat": 27.4900,
        "lon": 96.3800,
        "zoom": 11,
        "bounds": [[27.42, 96.31], [27.56, 96.45]],
        "bbox": [96.31, 27.42, 96.45, 27.56],
        "state": "Arunachal Pradesh (Eastern Himalayas)",
        "biome": "Subtropical & Tropical Wet Evergreen",
        "description": "Eastern Himalayan broadleaf and dipterocarp rainforest corridor."
    },
    "Dampa - Lushai Hills, Mizoram": {
        "lat": 23.6200,
        "lon": 92.4200,
        "zoom": 10,
        "bounds": [[23.52, 92.32], [23.72, 92.52]],
        "bbox": [92.32, 23.52, 92.52, 23.72],
        "state": "Mizoram (Northeast India)",
        "biome": "Indo-Burma Tropical Semi-Evergreen",
        "description": "Lushai hills bamboo and semi-evergreen rainforest corridor."
    },
    "Kawal - Godavari Belt, Telangana": {
        "lat": 19.1200,
        "lon": 78.9500,
        "zoom": 11,
        "bounds": [[19.04, 78.85], [19.20, 79.05]],
        "bbox": [78.85, 19.04, 79.05, 19.20],
        "state": "Telangana (Deccan Plateau)",
        "biome": "Southern Tropical Dry Deciduous Teak",
        "description": "Godavari basin teak and mixed dry deciduous sanctuary."
    },
    "Nallamala - Eastern Ghats, Andhra Pradesh": {
        "lat": 15.9500,
        "lon": 78.8800,
        "zoom": 10,
        "bounds": [[15.85, 78.76], [16.05, 79.00]],
        "bbox": [78.76, 15.85, 79.00, 16.05],
        "state": "Andhra Pradesh (Eastern Ghats)",
        "biome": "Eastern Ghats Dry & Moist Deciduous",
        "description": "Nagarjunasagar-Srisailam forest corridor across Krishna river."
    },
    "Wayanad - Nilgiri Biosphere, Kerala/Tamil Nadu": {
        "lat": 11.6850,
        "lon": 76.2700,
        "zoom": 11,
        "bounds": [[11.62, 76.20], [11.75, 76.34]],
        "bbox": [76.20, 11.62, 76.34, 11.75],
        "state": "Kerala / Tamil Nadu (Western Ghats)",
        "biome": "Tropical Moist & Evergreen",
        "description": "Western Ghats biodiversity hotspot and elephant corridor."
    },
    "Kalakad - Agasthyamalai, Tamil Nadu": {
        "lat": 8.6200,
        "lon": 77.3800,
        "zoom": 11,
        "bounds": [[8.52, 77.28], [8.72, 77.48]],
        "bbox": [77.28, 8.52, 77.48, 8.72],
        "state": "Tamil Nadu (Southern Western Ghats)",
        "biome": "Southern Montane Wet Evergreen",
        "description": "Agasthyamalai biosphere rainforest at India's southern peninsula."
    },
    "Great Nicobar & Andaman Rainforest, A&N Islands": {
        "lat": 7.0200,
        "lon": 93.7500,
        "zoom": 10,
        "bounds": [[6.80, 93.58], [7.24, 93.92]],
        "bbox": [93.58, 6.80, 93.92, 7.24],
        "state": "Andaman & Nicobar Islands (Bay of Bengal)",
        "biome": "Insular Tropical Wet Evergreen & Mangrove",
        "description": "Great Nicobar Biosphere Reserve tropical island rainforest."
    }
}

# Indian States & Union Territories bounding boxes for Pan-India screening
INDIA_STATES_BBOX: Dict[str, List[float]] = {
    "Andhra Pradesh": [76.76, 12.62, 84.76, 19.16],
    "Arunachal Pradesh": [91.55, 26.64, 97.41, 29.46],
    "Assam": [89.69, 24.13, 96.01, 27.97],
    "Bihar": [83.32, 24.28, 88.29, 27.52],
    "Chhattisgarh": [80.24, 17.78, 84.40, 24.10],
    "Goa": [73.68, 14.90, 74.34, 15.80],
    "Gujarat": [68.16, 20.12, 74.48, 24.71],
    "Himachal Pradesh": [75.58, 30.38, 79.01, 33.26],
    "Jharkhand": [83.33, 21.97, 87.95, 25.35],
    "Karnataka": [74.05, 11.59, 78.59, 18.45],
    "Kerala": [74.86, 8.29, 77.41, 12.79],
    "Madhya Pradesh": [74.03, 21.08, 82.81, 26.87],
    "Maharashtra": [72.65, 15.60, 80.90, 22.03],
    "Manipur": [93.03, 23.83, 94.78, 25.68],
    "Meghalaya": [89.82, 25.03, 92.80, 26.12],
    "Mizoram": [92.26, 21.94, 93.44, 24.52],
    "Nagaland": [93.33, 25.20, 95.24, 27.04],
    "Odisha": [81.38, 17.78, 87.49, 22.57],
    "Rajasthan": [69.48, 23.06, 78.27, 30.19],
    "Sikkim": [88.01, 27.08, 88.92, 28.13],
    "Tamil Nadu": [76.23, 8.08, 80.35, 13.56],
    "Telangana": [77.24, 15.84, 81.32, 19.92],
    "Tripura": [91.15, 22.94, 92.34, 24.53],
    "Uttar Pradesh": [77.09, 23.87, 84.63, 30.41],
    "Uttarakhand": [77.57, 28.72, 81.04, 31.46],
    "West Bengal": [85.82, 21.52, 89.88, 27.22],
    "Andaman & Nicobar Islands": [92.20, 6.74, 93.95, 13.68],
    "Jammu & Kashmir / Ladakh": [73.25, 32.28, 79.95, 37.08]
}


def get_utm_epsg_for_point(lon: float, lat: float) -> str:
    """
    Computes the appropriate WGS84 UTM EPSG code for any coordinate in India (or globally).
    India spans UTM Zones 42N (EPSG:32642) through 47N (EPSG:32647).
    """
    zone = int((lon + 180.0) / 6.0) + 1
    if lat >= 0:
        return f"EPSG:{32600 + zone}"
    return f"EPSG:{32700 + zone}"


def get_recommended_crs_for_bbox(bbox: List[float]) -> str:
    """
    Returns an appropriate metric CRS for area calculation:
    - For regions spanning > 6 degrees longitude (e.g., whole India or large states),
      returns WGS 84 / India NSF LCC (EPSG:7755).
    - For localized regions / districts / reserves, returns the center UTM EPSG code.
    """
    min_lon, min_lat, max_lon, max_lat = bbox
    if (max_lon - min_lon) > 6.0:
        return "EPSG:7755"
    center_lon = (min_lon + max_lon) / 2.0
    center_lat = (min_lat + max_lat) / 2.0
    return get_utm_epsg_for_point(center_lon, center_lat)


def recommend_scale_for_bbox(bbox: List[float], target_max_pixels: int = 1200) -> int:
    """
    Calculates a safe spatial resolution (in meters) for downloading GEE imagery
    without exceeding Earth Engine's single-request download limits (~32 MB / ~10M pixels).
    """
    min_lon, min_lat, max_lon, max_lat = bbox
    width_m = max(abs(max_lon - min_lon) * 103000.0, 1000.0)
    height_m = max(abs(max_lat - min_lat) * 111000.0, 1000.0)
    max_dim_m = max(width_m, height_m)

    raw_scale = max_dim_m / float(target_max_pixels)
    for s in [10, 20, 30, 60, 100, 250, 500, 1000, 2500]:
        if raw_scale <= s:
            return s
    return 5000


def get_realtime_comparison_windows(lookback_days: int = 90) -> Dict[str, str]:
    """
    Computes dynamic real-time bi-temporal comparison windows anchored to today's date:
    - Target (Current): [today - lookback_days, today]
    - Baseline (Same season 1 year prior): [today - 365 - lookback_days, today - 365]
    Comparing identical seasonal windows minimizes phenological false positives.
    """
    today = datetime.date.today()
    t2_end = today
    t2_start = today - datetime.timedelta(days=lookback_days)
    t1_end = today - datetime.timedelta(days=365)
    t1_start = t1_end - datetime.timedelta(days=lookback_days)
    return {
        "p1_start": t1_start.isoformat(),
        "p1_end": t1_end.isoformat(),
        "p2_start": t2_start.isoformat(),
        "p2_end": t2_end.isoformat(),
    }
