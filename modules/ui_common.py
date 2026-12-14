"""
ForestGuard AI - Dual-Theme UI Design System
Supports two seamless UI modes selectable from the sidebar:
1. Minimal Light (GastroLens): White canvas, charcoal ink, hairline borders, emerald accents.
2. Forest Dark (Deforestation): Deep forest-obsidian command center, emerald glow, dark GIS panels.
"""

import os
from typing import Dict, Optional
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from modules.database import init_db, get_app_setting, set_app_setting, update_user_theme
from modules.auth import (
    ensure_default_demo_user,
    register_user,
    authenticate_user,
    DEMO_USER_EMAIL,
    DEMO_USER_PASSWORD
)
from modules.demo_loader import seed_demo_database, run_demo_pipeline
from modules.india_regions import get_realtime_comparison_windows

THEME_LIGHT = "Light"
THEME_DARK = "Dark"
VALID_THEMES = (THEME_LIGHT, THEME_DARK)

_LEGACY_THEME_MAP = {
    "Minimal Light (GastroLens)": THEME_LIGHT,
    "Forest Dark (Deforestation)": THEME_DARK,
}


def _normalize_theme(val: Optional[str]) -> str:
    if val in VALID_THEMES:
        return val
    if val in _LEGACY_THEME_MAP:
        return _LEGACY_THEME_MAP[val]
    return THEME_LIGHT


def get_active_theme() -> str:
    """Returns the globally active UI theme synced across all modules and persisted in SQLite."""
    theme = st.session_state.get("active_ui_theme")
    if theme in VALID_THEMES:
        return theme
    stored = get_app_setting("ui_theme", THEME_LIGHT)
    resolved = _normalize_theme(stored)
    st.session_state["active_ui_theme"] = resolved
    st.session_state["ui_theme_choice"] = resolved
    return resolved


def set_active_theme(new_theme: str) -> None:
    """Updates global theme across session state, SQLite settings, and active user profile."""
    resolved = _normalize_theme(new_theme)
    st.session_state["active_ui_theme"] = resolved
    st.session_state["ui_theme_choice"] = resolved
    set_app_setting("ui_theme", resolved)
    auth_user = st.session_state.get("auth_user")
    if auth_user and auth_user.get("email"):
        auth_user["preferred_theme"] = resolved
        update_user_theme(auth_user["email"], resolved)


def _on_top_theme_change() -> None:
    """Callback when user changes theme in the top bar."""
    chosen = st.session_state.get("top_theme_widget")
    if chosen in VALID_THEMES:
        set_active_theme(chosen)
    else:
        other = THEME_DARK if get_active_theme() == THEME_LIGHT else THEME_LIGHT
        set_active_theme(other)


def is_dark_theme() -> bool:
    """Returns True if Forest Dark (Deforestation) mode is active."""
    return get_active_theme() == THEME_DARK


def apply_custom_theme():
    """Injects CSS for either Minimal Light (GastroLens) or Forest Dark (Deforestation) mode."""
    dark = is_dark_theme()

    if dark:
        css = """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
            html, body, .stApp, [class*="css"] {
                font-family: 'Inter', system-ui, -apple-system, sans-serif;
                background: radial-gradient(circle at 12% 0%, rgba(16, 185, 129, 0.12) 0%, rgba(7, 13, 11, 1) 45%),
                            linear-gradient(180deg, #070d0b 0%, #09120f 100%) !important;
                color: #f1f5f9 !important;
            }
            header[data-testid="stHeader"] { background: rgba(7, 13, 11, 0.85) !important; }
            section[data-testid="stSidebar"] {
                background: linear-gradient(180deg, #0a1410 0%, #070d0b 100%) !important;
                border-right: 1px solid rgba(16, 185, 129, 0.20) !important;
            }
            section[data-testid="stSidebar"] * { color: #e2e8f0 !important; }
            h1, h2, h3, h4, p, li, label, .stMarkdown { color: #f1f5f9; }
            .stCaption, small { color: #94a3b8 !important; }
            div[data-baseweb="select"] > div,
            div[data-baseweb="select"] > div > div,
            input, textarea {
                background-color: #0e1714 !important;
                color: #f1f5f9 !important;
                border-color: rgba(16, 185, 129, 0.30) !important;
            }
            div[data-baseweb="select"] svg {
                fill: #f1f5f9 !important;
                color: #f1f5f9 !important;
            }
            div[data-baseweb="popover"],
            div[data-baseweb="popover"] > div,
            div[data-baseweb="menu"],
            ul[data-baseweb="menu"],
            ul[role="listbox"],
            ul[role="listbox"] li,
            li[role="option"] {
                background-color: #0e1714 !important;
                color: #f1f5f9 !important;
            }
            li[role="option"] * {
                color: #f1f5f9 !important;
            }
            ul[role="listbox"] li:hover,
            li[role="option"]:hover,
            li[role="option"][aria-selected="true"] {
                background-color: rgba(16, 185, 129, 0.22) !important;
                color: #34d399 !important;
            }
            div[data-testid="stMetric"] {
                background: #0e1714;
                border: 1px solid rgba(16, 185, 129, 0.22);
                border-radius: 10px;
                padding: 12px 14px;
            }
            div[data-testid="stMetricValue"] { color: #f8fafc !important; }
            div[data-testid="stMetricLabel"] { color: #94a3b8 !important; }
            .gl-navbar {
                border-bottom: 1px solid rgba(16, 185, 129, 0.22);
                background: rgba(10, 20, 16, 0.85);
                padding: 12px 16px;
                border-radius: 10px;
                margin-bottom: 22px;
                display: flex;
                align-items: center;
                justify-content: space-between;
                flex-wrap: wrap;
                gap: 12px;
            }
            .gl-brand { display: flex; align-items: center; gap: 10px; flex-wrap: nowrap; white-space: nowrap; }
            .gl-logo-box {
                width: 34px; height: 34px; background: #10b981; border-radius: 6px;
                display: flex; align-items: center; justify-content: center;
                color: #052e16; font-weight: 800; font-size: 18px; flex-shrink: 0;
            }
            .gl-brand-name { font-weight: 700; font-size: 17px; letter-spacing: -0.02em; color: #f8fafc; white-space: nowrap; flex-shrink: 0; }
            .gl-brand-sub { font-size: 12px; color: #94a3b8; margin-left: 8px; padding-left: 10px; border-left: 1px solid rgba(148, 163, 184, 0.25); white-space: nowrap; flex-shrink: 0; }
            .gl-page-title { font-size: 32px; font-weight: 700; letter-spacing: -0.025em; color: #f8fafc; margin: 0 0 4px 0; line-height: 1.15; }
            .gl-page-sub { font-size: 15px; color: #94a3b8; margin: 0 0 18px 0; }
            .gl-hero-wrap { text-align: center; padding: 18px 12px 26px 12px; }
            .gl-pill {
                display: inline-block; padding: 4px 14px;
                border: 1px solid rgba(16, 185, 129, 0.35); border-radius: 9999px;
                font-size: 12px; font-weight: 600; color: #6ee7b7;
                background: rgba(16, 185, 129, 0.10); margin-bottom: 16px;
            }
            .gl-hero-h1 { font-size: 46px; font-weight: 800; letter-spacing: -0.03em; line-height: 1.1; color: #f8fafc; margin: 0 0 14px 0; }
            .gl-hero-p { font-size: 16.5px; color: #cbd5e1; max-width: 660px; margin: 0 auto 10px auto; line-height: 1.6; }
            .metric-card {
                background: linear-gradient(180deg, rgba(17, 29, 25, 0.94) 0%, rgba(11, 20, 17, 0.96) 100%);
                border: 1px solid rgba(16, 185, 129, 0.22);
                border-top: 3px solid #10b981;
                border-radius: 10px; padding: 22px 16px; text-align: center;
                margin-bottom: 12px; box-shadow: 0 4px 18px rgba(0, 0, 0, 0.35);
            }
            .metric-value { color: #34d399; font-size: 28px; font-weight: 700; letter-spacing: -0.02em; margin-bottom: 4px; }
            .metric-title { color: #cbd5e1; font-size: 13px; font-weight: 500; }
            .gl-card {
                background: rgba(15, 25, 21, 0.90);
                border: 1px solid rgba(148, 163, 184, 0.18);
                border-radius: 10px; padding: 20px; margin-bottom: 12px;
            }
            .gl-card:hover { border-color: #10b981; }
            .gl-card-head { font-weight: 700; font-size: 16px; color: #f8fafc; display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
            .gl-dot { width: 8px; height: 8px; background-color: #10b981; border-radius: 9999px; display: inline-block; }
            .gl-card-body { font-size: 13.5px; color: #cbd5e1; line-height: 1.5; }
            .gl-panel {
                background: rgba(15, 25, 21, 0.92);
                border: 1px solid rgba(16, 185, 129, 0.22);
                border-radius: 10px; padding: 18px 20px; margin-bottom: 14px; color: #f1f5f9;
            }
            .gl-panel-label { font-size: 11px; text-transform: uppercase; color: #6ee7b7; font-weight: 700; letter-spacing: 0.06em; margin-bottom: 10px; }
            .mode-badge-live {
                display: inline-flex; align-items: center; gap: 6px;
                background: rgba(16, 185, 129, 0.16); color: #34d399;
                border: 1px solid rgba(16, 185, 129, 0.45);
                padding: 4px 11px; border-radius: 9999px; font-size: 11.5px; font-weight: 600;
                white-space: nowrap; flex-shrink: 0;
            }
            .mode-badge-demo {
                display: inline-flex; align-items: center; gap: 6px;
                background: rgba(245, 158, 11, 0.15); color: #fbbf24;
                border: 1px solid rgba(245, 158, 11, 0.40);
                padding: 4px 11px; border-radius: 9999px; font-size: 11.5px; font-weight: 600;
                white-space: nowrap; flex-shrink: 0;
            }
            div[data-testid="stSegmentedControl"] div[data-baseweb="button-group"] {
                background-color: #0e1714 !important;
                border: 1px solid rgba(255, 255, 255, 0.25) !important;
                border-radius: 8px !important;
            }
            div[data-testid="stSegmentedControl"] button {
                background-color: transparent !important;
                color: #ffffff !important;
                border: none !important;
                min-width: 36px !important;
                padding: 4px 9px !important;
            }
            div[data-testid="stSegmentedControl"] button[aria-pressed="true"],
            div[data-testid="stSegmentedControl"] button[aria-checked="true"] {
                background-color: #ffffff !important;
                color: #000000 !important;
            }
            div[data-testid="stSegmentedControl"] button[aria-pressed="true"] *,
            div[data-testid="stSegmentedControl"] button[aria-checked="true"] * {
                color: #000000 !important;
                fill: #000000 !important;
            }
            .stButton > button[kind="primary"] {
                background-color: #10b981 !important; color: #052e16 !important;
                border: 1px solid #10b981 !important; border-radius: 8px !important; font-weight: 700 !important;
            }
            .stButton > button:not([kind="primary"]), .stDownloadButton > button {
                background-color: #0e1714 !important; color: #f1f5f9 !important;
                border: 1px solid rgba(16, 185, 129, 0.35) !important; border-radius: 8px !important; font-weight: 600 !important;
            }
            .stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid rgba(148, 163, 184, 0.2); background: transparent; }
            .stTabs [data-baseweb="tab"] { font-size: 14px; font-weight: 500; color: #94a3b8; padding: 8px 14px; background: transparent; }
            .stTabs [aria-selected="true"] { color: #34d399 !important; border-bottom: 2px solid #10b981 !important; font-weight: 600; }
            .disclaimer-box {
                background-color: rgba(15, 25, 21, 0.88);
                border: 1px solid rgba(148, 163, 184, 0.20);
                border-left: 4px solid #10b981;
                padding: 12px 16px; border-radius: 8px; font-size: 13px; color: #cbd5e1; margin: 14px 0 20px 0;
            }
        </style>
        """
    else:
        css = """
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
            html, body, .stApp, [class*="css"] {
                font-family: 'Inter', system-ui, -apple-system, sans-serif;
                background-color: #ffffff;
                color: #111111;
            }
            section[data-testid="stSidebar"] { background-color: #f9fafb; border-right: 1px solid #e5e7eb; }
            section[data-testid="stSidebar"] * { color: #111111; }
            .gl-navbar {
                border-bottom: 1px solid #e5e7eb; background: #ffffff;
                padding: 12px 0 14px 0; margin-bottom: 22px;
                display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px;
            }
            .gl-brand { display: flex; align-items: center; gap: 10px; flex-wrap: nowrap; white-space: nowrap; }
            .gl-logo-box {
                width: 34px; height: 34px; background-color: #000000; border-radius: 6px;
                display: flex; align-items: center; justify-content: center;
                color: #10b981; font-weight: 800; font-size: 18px; flex-shrink: 0;
            }
            .gl-brand-name { font-weight: 700; font-size: 17px; letter-spacing: -0.02em; color: #111111; white-space: nowrap; flex-shrink: 0; }
            .gl-brand-sub { font-size: 12px; color: #6b7280; margin-left: 8px; padding-left: 10px; border-left: 1px solid #e5e7eb; white-space: nowrap; flex-shrink: 0; }
            .gl-page-title { font-size: 32px; font-weight: 700; letter-spacing: -0.025em; color: #111111; margin: 0 0 4px 0; line-height: 1.15; }
            .gl-page-sub { font-size: 15px; color: #4b5563; margin: 0 0 18px 0; }
            .gl-hero-wrap { text-align: center; padding: 18px 12px 26px 12px; }
            .gl-pill {
                display: inline-block; padding: 4px 12px; border: 1px solid #d1d5db; border-radius: 9999px;
                font-size: 12px; font-weight: 500; color: #4b5563; background: #ffffff; margin-bottom: 16px;
            }
            .gl-hero-h1 { font-size: 46px; font-weight: 800; letter-spacing: -0.03em; line-height: 1.1; color: #111111; margin: 0 0 14px 0; }
            .gl-hero-p { font-size: 16.5px; color: #4b5563; max-width: 660px; margin: 0 auto 10px auto; line-height: 1.6; }
            .metric-card {
                background: #ffffff; border: 1px solid #e5e7eb; border-radius: 8px;
                padding: 22px 16px; text-align: center; transition: border-color 0.15s ease, box-shadow 0.15s ease; margin-bottom: 12px;
            }
            .metric-card:hover { border-color: #10b981; box-shadow: 0 4px 12px rgba(0, 0, 0, 0.04); }
            .metric-value { color: #111111; font-size: 28px; font-weight: 700; letter-spacing: -0.02em; margin-bottom: 4px; }
            .metric-title { color: #6b7280; font-size: 13px; font-weight: 500; }
            .gl-card { background: #ffffff; border: 1px solid #e5e7eb; border-radius: 8px; padding: 20px; transition: border-color 0.15s ease; margin-bottom: 12px; }
            .gl-card:hover { border-color: #10b981; }
            .gl-card-head { font-weight: 700; font-size: 16px; color: #111111; display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
            .gl-dot { width: 8px; height: 8px; background-color: #10b981; border-radius: 9999px; display: inline-block; }
            .gl-card-body { font-size: 13.5px; color: #4b5563; line-height: 1.5; }
            .gl-panel { background: #f9fafb; border: 1px solid #e5e7eb; border-radius: 8px; padding: 18px 20px; margin-bottom: 14px; color: #111111; }
            .gl-panel-label { font-size: 11px; text-transform: uppercase; color: #6b7280; font-weight: 600; letter-spacing: 0.06em; margin-bottom: 10px; }
            .mode-badge-live {
                display: inline-flex; align-items: center; gap: 6px; background: #ecfdf5; color: #059669;
                border: 1px solid #a7f3d0; padding: 4px 11px; border-radius: 9999px; font-size: 11.5px; font-weight: 600;
                white-space: nowrap; flex-shrink: 0;
            }
            .mode-badge-demo {
                display: inline-flex; align-items: center; gap: 6px; background: #f9fafb; color: #4b5563;
                border: 1px solid #d1d5db; padding: 4px 11px; border-radius: 9999px; font-size: 11.5px; font-weight: 600;
                white-space: nowrap; flex-shrink: 0;
            }
            div[data-testid="stSegmentedControl"] div[data-baseweb="button-group"] {
                background-color: #ffffff !important;
                border: 1px solid #d1d5db !important;
                border-radius: 8px !important;
            }
            div[data-testid="stSegmentedControl"] button {
                background-color: transparent !important;
                color: #111111 !important;
                border: none !important;
                min-width: 36px !important;
                padding: 4px 9px !important;
            }
            div[data-testid="stSegmentedControl"] button[aria-pressed="true"],
            div[data-testid="stSegmentedControl"] button[aria-checked="true"] {
                background-color: #000000 !important;
                color: #ffffff !important;
            }
            div[data-testid="stSegmentedControl"] button[aria-pressed="true"] *,
            div[data-testid="stSegmentedControl"] button[aria-checked="true"] * {
                color: #ffffff !important;
                fill: #ffffff !important;
            }
            .stButton > button[kind="primary"] {
                background-color: #000000 !important; color: #ffffff !important;
                border: 1px solid #000000 !important; border-radius: 6px !important; font-weight: 500 !important;
            }
            .stButton > button:not([kind="primary"]), .stDownloadButton > button {
                background-color: #ffffff !important; color: #111111 !important;
                border: 1px solid #d1d5db !important; border-radius: 6px !important; font-weight: 500 !important;
            }
            .stTabs [data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid #e5e7eb; background: transparent; }
            .stTabs [data-baseweb="tab"] { font-size: 14px; font-weight: 500; color: #4b5563; padding: 8px 14px; background: transparent; }
            .stTabs [aria-selected="true"] { color: #10b981 !important; border-bottom: 2px solid #10b981 !important; font-weight: 600; }
            .disclaimer-box {
                background-color: #f9fafb; border: 1px solid #e5e7eb; border-left: 3px solid #10b981;
                padding: 12px 16px; border-radius: 8px; font-size: 13px; color: #4b5563; margin: 14px 0 20px 0;
            }
        </style>
        """

    st.markdown(css, unsafe_allow_html=True)


def render_probability_bars(
    items: Dict[str, float],
    unit: str = "%",
    highlight_top: int = 1,
    panel_title: Optional[str] = None
):
    """
    Renders horizontal score bars styled after GastroLens-AI's ProbabilityBars.jsx.
    Emits single-line HTML (zero 4-space indentation) so Streamlit Markdown never renders raw HTML.
    """
    if not items:
        return
    dark = is_dark_theme()
    sorted_items = sorted(items.items(), key=lambda x: x[1], reverse=True)
    max_val = max(v for _, v in sorted_items) or 1.0

    track_bg = "#1e293b" if dark else "#f3f4f6"
    other_label = "#e2e8f0" if dark else "#374151"
    other_val = "#94a3b8" if dark else "#6b7280"
    other_bar = "#475569" if dark else "#9ca3af"
    top_text = "#34d399" if dark else "#10b981"

    parts = []
    if panel_title:
        parts.append(f'<div class="gl-panel"><div class="gl-panel-label">{panel_title}</div>')
    parts.append('<div style="display:flex; flex-direction:column; gap:12px;">')

    for idx, (label, val) in enumerate(sorted_items):
        is_top = idx < highlight_top
        width_pct = min(max((val / max_val) * 100.0, 2.0), 100.0) if val > 0 else 0.0
        l_col = top_text if is_top else other_label
        v_col = top_text if is_top else other_val
        b_col = "#10b981" if is_top else other_bar
        badge = '<span style="margin-left:8px; font-size:10px; background:#10b981; color:#ffffff; padding:1px 6px; border-radius:4px; font-weight:700;">TOP</span>' if idx == 0 else ""
        val_str = f"{val:,.2f}{unit}" if unit else f"{val:.3f}"

        parts.append(
            f'<div>'
            f'<div style="display:flex; justify-content:space-between; font-size:13.5px; margin-bottom:4px;">'
            f'<span style="font-weight:600; color:{l_col};">{label}{badge}</span>'
            f'<span style="font-family:monospace; font-weight:{"700" if is_top else "500"}; color:{v_col};">{val_str}</span>'
            f'</div>'
            f'<div style="height:8px; background-color:{track_bg}; border-radius:9999px; overflow:hidden;">'
            f'<div style="height:100%; width:{width_pct:.1f}%; background-color:{b_col}; border-radius:9999px;"></div>'
            f'</div>'
            f'</div>'
        )

    parts.append('</div>')
    if panel_title:
        parts.append('</div>')

    st.markdown("".join(parts), unsafe_allow_html=True)


def init_session_state():
    """Initializes global session state variables on first run using real-time rolling dates."""
    get_active_theme()
    if "auth_user" not in st.session_state:
        st.session_state["auth_user"] = None

    if "initialized" not in st.session_state:
        init_db()
        ensure_default_demo_user()
        seed_demo_database()

        win = get_realtime_comparison_windows()
        st.session_state["initialized"] = True
        st.session_state["mode"] = os.environ.get("FORESTWATCH_MODE", "LIVE" if os.environ.get("EE_PROJECT_ID") else "DEMO")
        st.session_state["current_analysis"] = None
        st.session_state["current_metadata"] = None
        st.session_state["current_alert"] = None
        st.session_state["selected_dataset_id"] = "melghat_geotiff_demo"
        st.session_state["loaded_early_array"] = None
        st.session_state["loaded_late_array"] = None

        try:
            demo_res = run_demo_pipeline("melghat_geotiff_demo")
            st.session_state["current_analysis"] = demo_res["detection_results"]
            st.session_state["current_metadata"] = {
                "analysis_id": "ANL-RT-INDIA-01",
                "region_name": demo_res["dataset_info"]["region"],
                "date_earlier": win["p1_start"],
                "date_later": win["p2_end"],
                "comparison_period": f"{win['p1_start']} to {win['p2_end']}",
                "is_georeferenced": demo_res["area_results"]["is_georeferenced"],
                "affected_area_ha": demo_res["area_results"]["affected_area_ha"],
                "affected_area_sqkm": demo_res["area_results"]["affected_area_sqkm"],
                "total_area_ha": demo_res["area_results"]["total_area_ha"],
                "crs": demo_res["area_results"]["crs"],
                "data_source": "Sentinel-2 MSI Level-2A (Pan-India Network)",
                "created_at": "Active Telemetry Session"
            }
            st.session_state["current_alert"] = demo_res["alert"]
        except Exception:
            pass


def render_sidebar():
    """Renders clean navigation sidebar showing auth state and operational controls."""
    with st.sidebar:
        dark = is_dark_theme()
        brand_text = "#f8fafc" if dark else "#111111"
        logo_bg = "#10b981" if dark else "#000000"
        logo_fg = "#052e16" if dark else "#10b981"

        st.markdown(
            f'<div style="display:flex; align-items:center; gap:10px; padding:4px 0 12px 0;">'
            f'<div style="width:30px; height:30px; background:{logo_bg}; border-radius:6px; display:flex; align-items:center; justify-content:center; color:{logo_fg}; font-weight:800; font-size:16px;">F</div>'
            f'<div style="font-weight:700; font-size:16px; color:{brand_text};">ForestGuard<span style="color:#10b981;">-AI</span></div>'
            f'</div>',
            unsafe_allow_html=True
        )

        mode = st.session_state.get("mode", "DEMO")
        if mode == "LIVE":
            st.markdown('<span class="mode-badge-live">● Live GEE Telemetry</span>', unsafe_allow_html=True)
        else:
            st.markdown('<span class="mode-badge-demo">● Offline Reference</span>', unsafe_allow_html=True)

        st.markdown("---")
        auth_user = st.session_state.get("auth_user")
        card_bg = "#0e1714" if dark else "#ffffff"
        card_border = "rgba(16, 185, 129, 0.25)" if dark else "#e5e7eb"
        sub_col = "#94a3b8" if dark else "#4b5563"

        if not auth_user:
            st.markdown(
                f'<div style="background:{card_bg}; border:1px solid {card_border}; border-radius:8px; padding:10px 12px; font-size:12.5px;">'
                f'<div style="color:{sub_col}; font-weight:600; font-size:10.5px; text-transform:uppercase;">Access Control</div>'
                f'<div style="color:{brand_text}; margin-top:4px;"><b>Status:</b> Sign-in required to unlock dashboards & telemetry.</div>'
                f'</div>',
                unsafe_allow_html=True
            )
            st.markdown("---")
            st.caption("Sentinel-2 · Hansen GFC · WDPA · Random Forest")
            return

        win = get_realtime_comparison_windows()
        st.markdown(
            f'<div style="background:{card_bg}; border:1px solid {card_border}; border-radius:8px; padding:10px 12px; font-size:12px;">'
            f'<div style="color:{sub_col}; font-weight:600; font-size:10.5px; text-transform:uppercase; letter-spacing:0.05em;">Signed In Operator</div>'
            f'<div style="color:{brand_text}; margin-top:4px; font-weight:600;">{auth_user.get("full_name", "Analyst")}</div>'
            f'<div style="color:#10b981; font-size:11.5px; font-weight:500;">{auth_user.get("role", "Forest Analyst")}</div>'
            f'</div>',
            unsafe_allow_html=True
        )

        st.markdown(
            f'<div style="background:{card_bg}; border:1px solid {card_border}; border-radius:8px; padding:10px 12px; font-size:12px; margin-top:8px;">'
            f'<div style="color:{sub_col}; font-weight:600; font-size:10.5px; text-transform:uppercase; letter-spacing:0.05em;">Rolling Window</div>'
            f'<div style="color:{brand_text}; margin-top:4px;"><b>Target:</b> {win["p2_start"]} &rarr; {win["p2_end"]}</div>'
            f'<div style="color:{sub_col};"><b>Baseline:</b> {win["p1_start"]} &rarr; {win["p1_end"]}</div>'
            f'</div>',
            unsafe_allow_html=True
        )

        st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
        if st.button("Reload Reference Dataset", use_container_width=True):
            with st.spinner("Reloading reference pipeline..."):
                seed_demo_database()
                demo_res = run_demo_pipeline("melghat_geotiff_demo")
                st.session_state["current_analysis"] = demo_res["detection_results"]
                st.session_state["current_metadata"] = {
                    "analysis_id": "ANL-RT-INDIA-01",
                    "region_name": demo_res["dataset_info"]["region"],
                    "date_earlier": win["p1_start"],
                    "date_later": win["p2_end"],
                    "comparison_period": f"{win['p1_start']} to {win['p2_end']}",
                    "is_georeferenced": demo_res["area_results"]["is_georeferenced"],
                    "affected_area_ha": demo_res["area_results"]["affected_area_ha"],
                    "affected_area_sqkm": demo_res["area_results"]["affected_area_sqkm"],
                    "total_area_ha": demo_res["area_results"]["total_area_ha"],
                    "crs": demo_res["area_results"]["crs"],
                    "data_source": "Sentinel-2 MSI Level-2A",
                    "created_at": "Active Session"
                }
                st.session_state["current_alert"] = demo_res["alert"]
                st.success("Reference data reloaded!")
                st.rerun()

        st.markdown("---")
        st.caption("Sentinel-2 · Hansen GFC · WDPA · Random Forest")


def _render_auth_gate():
    """Renders centered Login & Register tabs across any unauthenticated page access."""
    _, col_mid, _ = st.columns([1.0, 2.2, 1.0])
    with col_mid:
        st.markdown(
            '<div class="gl-hero-wrap" style="padding:10px 0 18px 0;">'
            '<div class="gl-pill">Authorized Forest Intelligence Access</div>'
            '<h2 class="gl-page-title" style="font-size:28px;">Sign in to ForestGuard-AI</h2>'
            '<p class="gl-page-sub" style="margin-bottom:4px;">Authenticate or register an analyst profile to access Pan-India telemetry, change detection, and alert management.</p>'
            '</div>',
            unsafe_allow_html=True
        )

        tab_login, tab_register = st.tabs(["Login", "Register"])

        with tab_login:
            with st.form("fg_login_form", clear_on_submit=False):
                login_email = st.text_input("Email Address", placeholder="analyst@forestguard.in")
                login_password = st.text_input("Password", type="password", placeholder="Enter your password")
                login_btn = st.form_submit_button("Sign In", type="primary", use_container_width=True)

            if login_btn:
                ok, msg, user = authenticate_user(login_email, login_password)
                if ok and user:
                    st.session_state["auth_user"] = user
                    st.rerun()
                else:
                    st.error(msg)

            st.markdown("<div style='height:4px;'></div>", unsafe_allow_html=True)
            if st.button("Quick Demo Analyst Sign-In", use_container_width=True):
                ensure_default_demo_user()
                ok, msg, user = authenticate_user(DEMO_USER_EMAIL, DEMO_USER_PASSWORD)
                if ok and user:
                    st.session_state["auth_user"] = user
                    st.rerun()
                else:
                    st.error(msg)
            st.caption(f"Demo Credentials: `{DEMO_USER_EMAIL}` / `{DEMO_USER_PASSWORD}`")

        with tab_register:
            with st.form("fg_register_form", clear_on_submit=False):
                reg_name = st.text_input("Full Name", placeholder="e.g. Priya Deshmukh")
                reg_email = st.text_input("Email Address", placeholder="name@institute.edu")
                reg_role = st.selectbox(
                    "Operational Role",
                    ["Forest Analyst", "Field Ranger", "GIS Researcher", "Administrator"]
                )
                reg_pw = st.text_input("Password", type="password", placeholder="Minimum 6 characters")
                reg_pw_confirm = st.text_input("Confirm Password", type="password", placeholder="Re-enter password")
                reg_btn = st.form_submit_button("Create Account & Sign In", type="primary", use_container_width=True)

            if reg_btn:
                if reg_pw != reg_pw_confirm:
                    st.error("Passwords do not match.")
                else:
                    ok, msg, user = register_user(
                        full_name=reg_name,
                        email=reg_email,
                        password=reg_pw,
                        role=reg_role,
                        preferred_theme=get_active_theme()
                    )
                    if ok and user:
                        st.session_state["auth_user"] = user
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)


def render_header(title: str, subtitle: str = "AI-Based Illegal Deforestation Detection, Risk Prediction & Prevention", is_landing: bool = False):
    """Renders top brand navbar with persistent top-bar theme switcher, auth user status/logout, and page gate."""
    dark = is_dark_theme()
    mode = st.session_state.get("mode", "DEMO")
    auth_user = st.session_state.get("auth_user")
    badge_html = (
        '<span class="mode-badge-live">● Live GEE Telemetry</span>'
        if mode == "LIVE"
        else '<span class="mode-badge-demo">● Offline Reference</span>'
    )

    # Keep global theme synced across all Streamlit pages
    current_theme = get_active_theme()
    st.session_state["top_theme_widget"] = current_theme

    if auth_user:
        col_brand, col_theme, col_user, col_logout = st.columns([6.6, 1.3, 1.9, 1.1], vertical_alignment="center")
    else:
        col_brand, col_theme, col_user = st.columns([7.3, 1.3, 1.8], vertical_alignment="center")
        col_logout = None

    with col_brand:
        st.markdown(
            f'<div class="gl-brand">'
            f'<div class="gl-logo-box">F</div>'
            f'<span class="gl-brand-name">ForestGuard<span style="color:#10b981;">-AI</span></span>'
            f'<span class="gl-brand-sub">Pan-India Deforestation Intelligence</span>'
            f'{badge_html}'
            f'</div>',
            unsafe_allow_html=True
        )

    with col_theme:
        st.segmented_control(
            "Theme",
            options=list(VALID_THEMES),
            format_func=lambda opt: ":material/light_mode:" if opt == THEME_LIGHT else ":material/dark_mode:",
            selection_mode="single",
            required=True,
            key="top_theme_widget",
            on_change=_on_top_theme_change,
            width="content",
            label_visibility="collapsed",
            help="Switch Light / Dark theme across all modules"
        )

    with col_user:
        if auth_user:
            pill_bg = "rgba(16, 185, 129, 0.14)" if dark else "#f3f4f6"
            pill_fg = "#f1f5f9" if dark else "#111827"
            pill_border = "rgba(16, 185, 129, 0.35)" if dark else "#e5e7eb"
            st.markdown(
                f'<div style="text-align:right; white-space:nowrap;">'
                f'<span style="display:inline-flex; align-items:center; gap:6px; background:{pill_bg}; color:{pill_fg}; '
                f'border:1px solid {pill_border}; padding:5px 12px; border-radius:9999px; font-size:12px; font-weight:600; white-space:nowrap;">'
                f'{auth_user.get("full_name", "Analyst")}'
                f'</span></div>',
                unsafe_allow_html=True
            )
        else:
            st.markdown('<div style="text-align:right; white-space:nowrap;"><span class="mode-badge-demo">Sign In Required</span></div>', unsafe_allow_html=True)

    if col_logout is not None:
        with col_logout:
            if st.button("Logout", key="top_logout_btn", use_container_width=True):
                st.session_state["auth_user"] = None
                st.rerun()

    border_col = "rgba(16, 185, 129, 0.22)" if dark else "#e5e7eb"
    st.markdown(f'<hr style="margin:6px 0 18px 0; border:none; border-top:1px solid {border_col};">', unsafe_allow_html=True)

    if not auth_user:
        _render_auth_gate()
        st.stop()

    if not is_landing:
        st.markdown(
            f'<div style="margin-bottom: 18px;">'
            f'<h1 class="gl-page-title">{title}</h1>'
            f'<p class="gl-page-sub">{subtitle}</p>'
            f'</div>',
            unsafe_allow_html=True
        )
