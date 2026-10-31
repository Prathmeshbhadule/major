"""
ForestWatch AI - UI Common & Theming Module
Provides common page configuration, GIS forest-green styling,
header banners, mode badges, and session state initialization.
"""

import os
import streamlit as st
from dotenv import load_dotenv

# Load .env file automatically
load_dotenv()

from modules.database import init_db
from modules.demo_loader import seed_demo_database, run_demo_pipeline


def apply_custom_theme():
    """Injects custom CSS for a modern, high-contrast environmental GIS dashboard."""
    st.markdown("""
    <style>
        /* Main background and fonts */
        .main {
            background-color: #fcfdfc;
        }
        
        /* Forest green accents */
        :root {
            --primary-forest: #1b5e20;
            --accent-green: #2e7d32;
            --light-forest: #e8f5e9;
            --text-dark: #1f2937;
        }

        /* Metric cards styling */
        .metric-card {
            background: white;
            border-radius: 8px;
            padding: 16px 20px;
            box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
            border-left: 5px solid #2e7d32;
            margin-bottom: 12px;
        }
        .metric-title {
            color: #6b7280;
            font-size: 13px;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }
        .metric-value {
            color: #111827;
            font-size: 26px;
            font-weight: 700;
            margin: 4px 0;
        }
        .metric-sub {
            color: #4b5563;
            font-size: 12px;
        }

        /* Mode Badges */
        .mode-badge-demo {
            display: inline-block;
            background-color: #fff3cd;
            color: #856404;
            border: 1px solid #ffeeba;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 0.5px;
        }
        .mode-badge-live {
            display: inline-block;
            background-color: #d1ecf1;
            color: #0c5460;
            border: 1px solid #bee5eb;
            padding: 4px 10px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: 700;
            letter-spacing: 0.5px;
        }

        /* Status indicators */
        .severity-high {
            color: #dc2626;
            font-weight: 700;
        }
        .severity-med {
            color: #d97706;
            font-weight: 700;
        }
        .severity-low {
            color: #2563eb;
            font-weight: 700;
        }

        /* Disclaimer callout box */
        .disclaimer-box {
            background-color: #f8fafc;
            border-left: 4px solid #64748b;
            padding: 12px 16px;
            border-radius: 4px;
            font-size: 13px;
            color: #334155;
            margin: 10px 0 20px 0;
        }
    </style>
    """, unsafe_allow_html=True)


def init_session_state():
    """Initializes global session state variables on first run."""
    if "initialized" not in st.session_state:
        # Initialize SQLite DB
        init_db()
        # Seed initial demo data
        seed_demo_database()
        
        st.session_state["initialized"] = True
        st.session_state["mode"] = os.environ.get("FORESTWATCH_MODE", "DEMO")
        st.session_state["current_analysis"] = None
        st.session_state["current_metadata"] = None
        st.session_state["current_alert"] = None
        st.session_state["selected_dataset_id"] = "melghat_geotiff_demo"
        st.session_state["loaded_early_array"] = None
        st.session_state["loaded_late_array"] = None

        # Pre-load demo pipeline once into session state
        try:
            demo_res = run_demo_pipeline("melghat_geotiff_demo")
            st.session_state["current_analysis"] = demo_res["detection_results"]
            st.session_state["current_metadata"] = {
                "analysis_id": f"ANL-DEMO-MELGHAT",
                "region_name": demo_res["dataset_info"]["region"],
                "date_earlier": demo_res["dataset_info"]["date_earlier"],
                "date_later": demo_res["dataset_info"]["date_later"],
                "comparison_period": f"{demo_res['dataset_info']['date_earlier']} to {demo_res['dataset_info']['date_later']}",
                "is_georeferenced": demo_res["area_results"]["is_georeferenced"],
                "affected_area_ha": demo_res["area_results"]["affected_area_ha"],
                "affected_area_sqkm": demo_res["area_results"]["affected_area_sqkm"],
                "total_area_ha": demo_res["area_results"]["total_area_ha"],
                "crs": demo_res["area_results"]["crs"],
                "data_source": "Sentinel-2 (Simulated Demonstration)",
                "created_at": "Demonstration Session"
            }
            st.session_state["current_alert"] = demo_res["alert"]
        except Exception as e:
            pass


def render_sidebar():
    """Renders persistent sidebar elements across all pages."""
    with st.sidebar:
        st.markdown("### 🌲 ForestWatch AI")
        mode = st.session_state.get("mode", "DEMO")
        if mode == "DEMO":
            st.markdown('<span class="mode-badge-demo">🟡 DEMO MODE (Offline)</span>', unsafe_allow_html=True)
        else:
            st.markdown('<span class="mode-badge-live">🟢 LIVE DATA MODE</span>', unsafe_allow_html=True)

        st.markdown("---")
        st.markdown("**Demonstration Controls**")
        
        if st.button("🔄 Load Demo Data", use_container_width=True, help="Loads bundled sample Sentinel-2 dataset and runs detection pipeline"):
            with st.spinner("Loading bundled demonstration data..."):
                seed_demo_database()
                demo_res = run_demo_pipeline("melghat_geotiff_demo")
                st.session_state["current_analysis"] = demo_res["detection_results"]
                st.session_state["current_metadata"] = {
                    "analysis_id": "ANL-DEMO-MELGHAT",
                    "region_name": demo_res["dataset_info"]["region"],
                    "date_earlier": demo_res["dataset_info"]["date_earlier"],
                    "date_later": demo_res["dataset_info"]["date_later"],
                    "comparison_period": f"{demo_res['dataset_info']['date_earlier']} to {demo_res['dataset_info']['date_later']}",
                    "is_georeferenced": demo_res["area_results"]["is_georeferenced"],
                    "affected_area_ha": demo_res["area_results"]["affected_area_ha"],
                    "affected_area_sqkm": demo_res["area_results"]["affected_area_sqkm"],
                    "total_area_ha": demo_res["area_results"]["total_area_ha"],
                    "crs": demo_res["area_results"]["crs"],
                    "data_source": "Sentinel-2 (Simulated Demonstration)",
                    "created_at": "Demonstration Session"
                }
                st.session_state["current_alert"] = demo_res["alert"]
                st.success("Loaded demo dataset (Melghat Tiger Reserve)!")
                st.rerun()

        st.markdown("---")
        st.markdown("<small style='color: #6b7280;'>ForestWatch AI v1.0<br>Autonomous Earth Observation</small>", unsafe_allow_html=True)


def render_header(title: str, subtitle: str = "AI-Based Illegal Deforestation Detection, Risk Prediction & Prevention"):
    """Renders consistent top banner and title."""
    col1, col2 = st.columns([3, 1])
    with col1:
        st.title(title)
        st.caption(subtitle)
    with col2:
        mode = st.session_state.get("mode", "DEMO")
        st.markdown("<div style='text-align: right; padding-top: 20px;'>", unsafe_allow_html=True)
        if mode == "DEMO":
            st.markdown('<span class="mode-badge-demo">🟡 DEMO MODE (Offline)</span>', unsafe_allow_html=True)
        else:
            st.markdown('<span class="mode-badge-live">🟢 LIVE SATELLITE MODE</span>', unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)
    st.markdown("---")
