"""
ForestGuard AI - Executive Pan-India Dashboard
Styled after GastroLens-AI's minimalist white/emerald Vite+Tailwind architecture:
Centered Hero, 4-Col Stat Grid, ProbabilityBars State Analytics, 2x2 Biome Cards & 01/02/03 Workflow.
"""

import os
import json
import datetime
import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt

from modules.ui_common import (
    apply_custom_theme,
    init_session_state,
    render_sidebar,
    render_header,
    render_probability_bars,
    is_dark_theme
)
from modules.database import get_summary_stats, get_all_analyses
from modules.demo_loader import seed_demo_database
from modules.india_regions import INDIA_FOREST_REGIONS, INDIA_STATES_BBOX, get_realtime_comparison_windows
from src.gee_client import GEEClient

st.set_page_config(
    page_title="ForestGuard-AI | Pan-India Deforestation Intelligence",
    page_icon="🌲",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("ForestGuard-AI", is_landing=True)

win = get_realtime_comparison_windows()
state_csv_path = "outputs/tables/india_state_screening.csv"
telemetry_meta_path = "outputs/reports/pan_india_telemetry.json"
df_states = pd.read_csv(state_csv_path) if os.path.exists(state_csv_path) else pd.DataFrame()
telemetry_meta = {}
if os.path.exists(telemetry_meta_path):
    try:
        with open(telemetry_meta_path, "r", encoding="utf-8") as f:
            telemetry_meta = json.load(f)
    except Exception:
        telemetry_meta = {}

stats = get_summary_stats()
analyses = get_all_analyses(limit=12)

# ==========================================
# 1. GASTROLENS-STYLE CENTERED HERO
# ==========================================
latest_obs = telemetry_meta.get("latest_scene_date", win["p2_end"])
st.markdown(f"""
<div class="gl-hero-wrap">
    <div class="gl-pill">Sentinel-2 · Hansen GFC · Random Forest · Latest Pass: {latest_obs}</div>
    <h1 class="gl-hero-h1" style="font-size: 40px;">
        AI-Based System for <span style="color:#10b981;">Illegal Deforestation</span><br>
        Detection, Risk Prediction, and Prevention
    </h1>
    <p class="gl-hero-p">
        Real-time multi-spectral satellite monitoring across India — comparing <b>{win['p2_start']} → {win['p2_end']}</b>
        against prior-year baselines to screen protected sanctuaries and prioritize field inspections.
    </p>
</div>
""", unsafe_allow_html=True)

_, c_cta1, c_cta2, _ = st.columns([1.4, 1.1, 1.1, 1.4])
with c_cta1:
    if st.button("Analyze Satellite Imagery →", type="primary", use_container_width=True):
        st.switch_page("pages/2_Satellite_Data.py")
with c_cta2:
    if st.button("Explore India Map", use_container_width=True):
        st.switch_page("pages/5_Interactive_Map.py")

st.markdown("<div style='height: 24px;'></div>", unsafe_allow_html=True)

# ==========================================
# 2. MINIMAL 4-COLUMN METRIC GRID
# ==========================================
total_forest_ha = float(df_states["Baseline Forest (ha)"].sum()) if not df_states.empty else 0.0
total_dist_ha = float(df_states["Candidate Disturbance (ha)"].sum()) if not df_states.empty else stats.get("total_forest_loss_ha", 0.0)
states_count = len(df_states) if not df_states.empty else len(INDIA_STATES_BBOX)

col1, col2, col3, col4 = st.columns(4)
with col1:
    forest_disp = f"{total_forest_ha/1e6:.2f}M ha" if total_forest_ha >= 1e6 else f"{states_count} States"
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{forest_disp}</div>
        <div class="metric-title">Forest Cover Screened</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{total_dist_ha:,.0f} ha</div>
        <div class="metric-title">Candidate Canopy Loss</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{len(INDIA_FOREST_REGIONS)-1}</div>
        <div class="metric-title">Monitored Biomes</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{stats.get('active_alerts', 0)}</div>
        <div class="metric-title">Active Ranger Alerts</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<div style='height: 22px;'></div>", unsafe_allow_html=True)

# ==========================================
# 3. PAN-INDIA LIVE TELEMETRY & PROBABILITY BARS
# ==========================================
c_hd1, c_hd2 = st.columns([3, 1])
with c_hd1:
    st.markdown("### Pan-India State Canopy Disturbance")
    st.caption(f"Live Sentinel-2 dNDVI >= 0.20 (Hansen forest masked) | Window: {win['p2_start']} to {win['p2_end']}")
with c_hd2:
    if st.button("Sync Live Pan-India GEE", use_container_width=True):
        with st.spinner("Querying Google Earth Engine across Indian states..."):
            gee = GEEClient()
            if not gee.is_authenticated:
                st.error(gee.auth_message)
            else:
                target_states = [
                    "Assam", "Arunachal Pradesh", "Madhya Pradesh", "Maharashtra",
                    "Chhattisgarh", "Odisha", "Kerala", "Karnataka",
                    "Uttarakhand", "Jharkhand", "Telangana", "West Bengal",
                    "Mizoram", "Meghalaya", "Gujarat", "Jammu & Kashmir / Ladakh"
                ]
                ok_scan, scan_msg, df_new = gee.scan_india_states_gee(
                    win["p1_start"], win["p1_end"], win["p2_start"], win["p2_end"],
                    ndvi_drop_threshold=0.20, max_cloud_cover=30.0, state_names=target_states
                )
                if ok_scan and not df_new.empty:
                    os.makedirs("outputs/tables", exist_ok=True)
                    os.makedirs("outputs/reports", exist_ok=True)
                    df_new.to_csv(state_csv_path, index=False)
                    meta_new = {
                        "window_baseline": f"{win['p1_start']} to {win['p1_end']}",
                        "window_target": f"{win['p2_start']} to {win['p2_end']}",
                        "latest_scene_date": latest_obs,
                        "states_screened": len(df_new),
                        "updated_utc": datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
                    }
                    with open(telemetry_meta_path, "w", encoding="utf-8") as f:
                        json.dump(meta_new, f, indent=2)
                    seed_demo_database()
                    st.success(scan_msg)
                    st.rerun()
                else:
                    st.error(scan_msg)

if not df_states.empty:
    c_left, c_right = st.columns([1.05, 1.35])
    with c_left:
        top_bars = df_states.sort_values(by="Candidate Disturbance (ha)", ascending=False).head(6)
        bar_dict = dict(zip(top_bars["State"], top_bars["Candidate Disturbance (ha)"]))
        render_probability_bars(
            bar_dict,
            unit=" ha",
            highlight_top=2,
            panel_title="Top Affected States (Disturbance Area)"
        )

    with c_right:
        dark = is_dark_theme()
        chart_bg = "#0b1210" if dark else "#ffffff"
        text_col = "#f1f5f9" if dark else "#111111"
        axis_col = "#94a3b8" if dark else "#4b5563"
        grid_col = "#334155" if dark else "#e5e7eb"
        other_bar = "#475569" if dark else "#111111"

        top_df = df_states.sort_values(by="Candidate Disturbance (ha)", ascending=False).head(10)
        fig, ax = plt.subplots(figsize=(6.0, 3.6), facecolor=chart_bg)
        ax.set_facecolor(chart_bg)

        names = top_df["State"].tolist()[::-1]
        vals = top_df["Candidate Disturbance (ha)"].tolist()[::-1]
        colors = ["#10b981" if i >= len(vals) - 2 else other_bar for i in range(len(vals))]

        bars = ax.barh(names, vals, color=colors, height=0.58)
        ax.set_xlabel("Candidate Disturbance Area (ha)", fontsize=9, color=axis_col)
        ax.tick_params(colors=axis_col, labelsize=8.5)
        ax.set_xlim(0, max(max(vals) * 1.25, 10))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(grid_col)
        ax.spines["bottom"].set_color(grid_col)
        ax.grid(axis="x", linestyle="--", alpha=0.5, color=grid_col)

        for bar in bars:
            w = bar.get_width()
            ax.text(w + max(vals) * 0.02, bar.get_y() + bar.get_height() / 2, f"{w:,.1f} ha",
                    va="center", ha="left", fontsize=8, fontweight="bold", color=text_col)

        plt.tight_layout()
        st.pyplot(fig)

    with st.expander("View Full Pan-India State Screening Table", expanded=False):
        st.dataframe(df_states, use_container_width=True, hide_index=True)

st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)

# ==========================================
# 4. 2x2 BIOME & CAPABILITY CARDS (matches CLASSES)
# ==========================================
sub_txt = "#94a3b8" if is_dark_theme() else "#4b5563"
st.markdown("<h2 style='text-align:center; font-size:26px; font-weight:700; margin-bottom:4px;'>Four Core Surveillance Modules</h2>", unsafe_allow_html=True)
st.markdown(f"<p style='text-align:center; color:{sub_txt}; font-size:14px; margin-bottom:18px;'>End-to-end satellite earth observation and machine-learning prevention pipeline</p>", unsafe_allow_html=True)

g1, g2 = st.columns(2)
with g1:
    st.markdown(
        '<div class="gl-card"><div class="gl-card-head"><span class="gl-dot"></span> Bi-Temporal NDVI Detection</div>'
        '<div class="gl-card-body">Cloud-masked Sentinel-2 Level-2A surface reflectance composites with dynamic UTM metric area calculation across all Indian zones.</div></div>'
        '<div class="gl-card"><div class="gl-card-head"><span class="gl-dot"></span> AI Risk Prediction</div>'
        '<div class="gl-card-body">Random Forest spatial vulnerability classifier trained on historical loss density, slope, forest edge distance, and access proxies.</div></div>',
        unsafe_allow_html=True
    )

with g2:
    st.markdown(
        '<div class="gl-card"><div class="gl-card-head"><span class="gl-dot"></span> Protected-Area Screening</div>'
        '<div class="gl-card-body">Automated WDPA spatial overlay separating candidate canopy disturbance across Core Tiger Sanctuaries and Eco-Sensitive Buffers.</div></div>'
        '<div class="gl-card"><div class="gl-card-head"><span class="gl-dot"></span> Prevention Prioritization</div>'
        '<div class="gl-card-body">Multi-Criteria Decision Analysis (MCDA) ranking zones for field verification and forest beat patrol planning.</div></div>',
        unsafe_allow_html=True
    )

st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

# ==========================================
# 5. HOW IT WORKS (01 / 02 / 03)
# ==========================================
st.markdown("<h2 style='text-align:center; font-size:26px; font-weight:700; margin-bottom:16px;'>How It Works</h2>", unsafe_allow_html=True)
s1, s2, s3 = st.columns(3)
with s1:
    st.markdown(
        '<div class="gl-card"><div style="color:#10b981; font-family:monospace; font-size:13px; font-weight:700; margin-bottom:6px;">01</div>'
        '<div class="gl-card-head" style="font-size:17px;">Ingest</div>'
        '<div class="gl-card-body">Query cloud-masked Sentinel-2 imagery across any Indian state, reserve, or custom bounding box.</div></div>',
        unsafe_allow_html=True
    )
with s2:
    st.markdown(
        '<div class="gl-card"><div style="color:#10b981; font-family:monospace; font-size:13px; font-weight:700; margin-bottom:6px;">02</div>'
        '<div class="gl-card-head" style="font-size:17px;">Detect &amp; Screen</div>'
        '<div class="gl-card-body">Compute dNDVI canopy drops, vectorize disturbed patches, and intersect against WDPA sanctuary perimeters.</div></div>',
        unsafe_allow_html=True
    )
with s3:
    st.markdown(
        '<div class="gl-card"><div style="color:#10b981; font-family:monospace; font-size:13px; font-weight:700; margin-bottom:6px;">03</div>'
        '<div class="gl-card-head" style="font-size:17px;">Predict &amp; Prevent</div>'
        '<div class="gl-card-body">Score high-risk zones with Random Forest and rank inspection targets for ground ranger verification.</div></div>',
        unsafe_allow_html=True
    )

st.markdown("---")

# ==========================================
# 6. RECENT SURVEILLANCE RUNS
# ==========================================
st.markdown("### Recent Pan-India Surveillance Runs")
if analyses:
    df_analyses = pd.DataFrame(analyses)
    display_df = df_analyses[[
        "analysis_id", "region_name", "comparison_period",
        "method", "change_percentage", "data_source"
    ]].copy()
    display_df.columns = [
        "Analysis ID", "Region", "Observation Window",
        "Method", "Change Rate %", "Data Source"
    ]
    display_df["Change Rate %"] = display_df["Change Rate %"].apply(lambda v: f"{v:.2f}%")
    st.dataframe(display_df, use_container_width=True, hide_index=True)

st.markdown("""
<div class="disclaimer-box">
    <b>Scientific Integrity Protocol:</b> Real-time Sentinel-2 dNDVI anomalies and Hansen forest-cover overlays serve as early-warning indicators of canopy alteration.
    They do not independently verify illegal logging; field verification and land-tenure validation remain mandatory.
</div>
""", unsafe_allow_html=True)
