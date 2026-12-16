"""
ForestGuard AI - Executive Pan-India Dashboard
Styled with the ForestUI satellite-patrol dark glass design system:
Left-aligned Hero + Patrol HUD, Partner Band, 4-Col Stat Strip, ProbabilityBars State Analytics,
2x2 Capability Cards with corner brackets & 01/02/03 Workflow.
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

total_forest_ha = float(df_states["Baseline Forest (ha)"].sum()) if not df_states.empty else 0.0
total_dist_ha = float(df_states["Candidate Disturbance (ha)"].sum()) if not df_states.empty else stats.get("total_forest_loss_ha", 0.0)
states_count = len(df_states) if not df_states.empty else len(INDIA_STATES_BBOX)
latest_obs = telemetry_meta.get("latest_scene_date", win["p2_end"])
active_alerts_count = stats.get("active_alerts", 0)
dark = is_dark_theme()

# ==========================================
# 1. FORESTUI HERO + LIVE PATROL HUD
# ==========================================
col_hero, col_hud = st.columns([1.75, 1.0], vertical_alignment="bottom")

with col_hero:
    st.markdown(f"""
    <div class="gl-hero-wrap">
        <div class="gl-pill">◇ AI ILLEGAL LOGGING DETECTION · PAN-INDIA SENTINEL-2</div>
        <h1 class="gl-hero-h1">
            Catch canopy loss<br>
            before the <span class="forest-accent">forest falls.</span>
        </h1>
        <p class="gl-hero-p">
            Real-time multi-spectral satellite monitoring across India — comparing
            <b>{win['p2_start']} → {win['p2_end']}</b> against prior-year baselines to screen
            protected sanctuaries and prioritize field inspections.
        </p>
    </div>
    """, unsafe_allow_html=True)

    c_cta1, c_cta2, _ = st.columns([1.15, 1.05, 0.9])
    with c_cta1:
        if st.button("Analyze Satellite Imagery →", type="primary", use_container_width=True):
            st.switch_page("pages/2_Satellite_Data.py")
    with c_cta2:
        if st.button("Explore India Map", use_container_width=True):
            st.switch_page("pages/5_Interactive_Map.py")

    star_col = "#ae9550" if dark else "#d97706"
    dim_col = "#5c6877" if dark else "#6b7280"
    txt_col = "#e5eef5" if dark else "#111111"
    st.markdown(
        f'<div style="margin-top:14px; font-family:\'JetBrains Mono\',monospace; font-size:11px; color:{dim_col}; letter-spacing:0.04em;">'
        f'<span style="color:{star_col};">★★★★★</span> '
        f'<span style="color:{txt_col}; font-weight:600;">Latest Pass: {latest_obs}</span> · '
        f'Sentinel-2 L2A · Hansen GFC · WDPA · Random Forest'
        f'</div>',
        unsafe_allow_html=True
    )

with col_hud:
    forest_hud_str = f"{total_forest_ha/1e6:.2f}M ha" if total_forest_ha >= 1e6 else f"{states_count} States"
    mode_label = "LIVE" if st.session_state.get("mode") == "LIVE" else "REF"
    st.markdown(f"""
    <div class="forest-hud">
        <div class="forest-hud-live"><span class="forest-hud-dot"></span> PATROL SCAN · {mode_label}</div>
        <div>SRC &nbsp;&nbsp;<span class="forest-hud-val">Sentinel-2 + Hansen GFC</span></div>
        <div>AOI &nbsp;&nbsp;<span class="forest-hud-val">{states_count} States · {forest_hud_str}</span></div>
        <div>LOSS &nbsp;<span class="forest-hud-alert">{total_dist_ha:,.0f} ha</span> &nbsp;·&nbsp; <span class="forest-hud-val">{active_alerts_count} alerts</span></div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("""
<div class="forest-partner-band">
    <span class="forest-partner-label">Powered By</span>
    <div class="forest-partner-items">
        <span>ESA Sentinel-2</span>
        <span>Google Earth Engine</span>
        <span>Hansen GFC</span>
        <span>UNEP-WCMC WDPA</span>
        <span>NASA FIRMS</span>
    </div>
</div>
""", unsafe_allow_html=True)

# ==========================================
# 2. 4-COLUMN FORESTUI STAT STRIP
# ==========================================
col1, col2, col3, col4 = st.columns(4)
with col1:
    if total_forest_ha >= 1e6:
        f_num, f_unit = f"{total_forest_ha/1e6:.2f}", "M ha"
    else:
        f_num, f_unit = f"{states_count}", "States"
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{f_num}<span class="metric-unit">{f_unit}</span></div>
        <div class="metric-title">Forest Cover Screened</div>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{total_dist_ha:,.0f}<span class="metric-unit">ha</span></div>
        <div class="metric-title">Candidate Canopy Loss</div>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{len(INDIA_FOREST_REGIONS)-1}<span class="metric-unit">+</span></div>
        <div class="metric-title">Monitored Biomes</div>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown(f"""
    <div class="metric-card">
        <div class="metric-value">{active_alerts_count}<span class="metric-unit">active</span></div>
        <div class="metric-title">Active Ranger Alerts</div>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<div style='height: 18px;'></div>", unsafe_allow_html=True)

# ==========================================
# 3. PAN-INDIA LIVE TELEMETRY & PROBABILITY BARS
# ==========================================
c_hd1, c_hd2 = st.columns([3, 1], vertical_alignment="bottom")
with c_hd1:
    st.markdown('<span class="forest-eyebrow">◇ PAN-INDIA TELEMETRY · LIVE</span>', unsafe_allow_html=True)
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
        chart_bg = "#0a0f16" if dark else "#ffffff"
        text_col = "#e5eef5" if dark else "#111111"
        axis_col = "#8b97a6" if dark else "#4b5563"
        grid_col = "#1f2a37" if dark else "#e5e7eb"
        top_bar_col = "#2cdab3" if dark else "#10b981"
        other_bar = "#253342" if dark else "#111111"

        top_df = df_states.sort_values(by="Candidate Disturbance (ha)", ascending=False).head(10)
        fig, ax = plt.subplots(figsize=(6.0, 3.6), facecolor=chart_bg)
        ax.set_facecolor(chart_bg)

        names = top_df["State"].tolist()[::-1]
        vals = top_df["Candidate Disturbance (ha)"].tolist()[::-1]
        colors = [top_bar_col if i >= len(vals) - 2 else other_bar for i in range(len(vals))]

        bars = ax.barh(names, vals, color=colors, height=0.58)
        ax.set_xlabel("Candidate Disturbance Area (ha)", fontsize=9, color=axis_col)
        ax.tick_params(colors=axis_col, labelsize=8.5)
        ax.set_xlim(0, max(max(vals) * 1.25, 10))
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.spines["left"].set_color(grid_col)
        ax.spines["bottom"].set_color(grid_col)
        ax.grid(axis="x", linestyle="--", alpha=0.45, color=grid_col)

        for bar in bars:
            w = bar.get_width()
            ax.text(w + max(vals) * 0.02, bar.get_y() + bar.get_height() / 2, f"{w:,.1f} ha",
                    va="center", ha="left", fontsize=8, fontweight="bold", color=text_col)

        plt.tight_layout()
        st.pyplot(fig)

    with st.expander("View Full Pan-India State Screening Table", expanded=False):
        st.dataframe(df_states, use_container_width=True, hide_index=True)

st.markdown("<div style='height: 22px;'></div>", unsafe_allow_html=True)

# ==========================================
# 4. 2x2 CAPABILITY CARDS (FORESTUI GLASS GRID)
# ==========================================
sub_txt = "#8b97a6" if dark else "#4b5563"
st.markdown('<span class="forest-eyebrow">◇ CAPABILITIES</span>', unsafe_allow_html=True)
st.markdown("<h2 style='font-size:32px; font-weight:600; margin:0 0 6px 0;'>Four core <span class='forest-accent'>surveillance</span> modules</h2>", unsafe_allow_html=True)
st.markdown(f"<p style='color:{sub_txt}; font-size:15px; max-width:640px; margin-bottom:20px;'>End-to-end satellite earth observation and machine-learning prevention pipeline built for rapid sanctuary screening.</p>", unsafe_allow_html=True)

icon_activity = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>'
icon_sparkle = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v3m0 12v3M3 12h3m12 0h3m-2.6-6.4-2.1 2.1m-8.6 8.6-2.1 2.1m0-12.8 2.1 2.1m8.6 8.6 2.1 2.1"/></svg>'
icon_shield = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/></svg>'
icon_map = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6"/><line x1="8" y1="2" x2="8" y2="18"/><line x1="16" y1="6" x2="16" y2="22"/></svg>'

g1, g2 = st.columns(2)
with g1:
    st.markdown(
        f'<div class="gl-card"><div class="forest-icon-chip">{icon_activity}</div>'
        '<div class="gl-card-head">Bi-Temporal NDVI Detection</div>'
        '<div class="gl-card-body">Cloud-masked Sentinel-2 Level-2A surface reflectance composites with dynamic UTM metric area calculation across all Indian zones.</div></div>'
        f'<div class="gl-card"><div class="forest-icon-chip">{icon_sparkle}</div>'
        '<div class="gl-card-head">AI Risk Prediction</div>'
        '<div class="gl-card-body">Random Forest spatial vulnerability classifier trained on historical loss density, slope, forest edge distance, and access proxies.</div></div>',
        unsafe_allow_html=True
    )

with g2:
    st.markdown(
        f'<div class="gl-card"><div class="forest-icon-chip">{icon_shield}</div>'
        '<div class="gl-card-head">Protected-Area Screening</div>'
        '<div class="gl-card-body">Automated WDPA spatial overlay separating candidate canopy disturbance across Core Tiger Sanctuaries and Eco-Sensitive Buffers.</div></div>'
        f'<div class="gl-card"><div class="forest-icon-chip">{icon_map}</div>'
        '<div class="gl-card-head">Prevention Prioritization</div>'
        '<div class="gl-card-body">Multi-Criteria Decision Analysis (MCDA) ranking zones for field verification and forest beat patrol planning.</div></div>',
        unsafe_allow_html=True
    )

st.markdown("<div style='height: 20px;'></div>", unsafe_allow_html=True)

# ==========================================
# 5. HOW IT WORKS (FORESTUI STEP ROW)
# ==========================================
st.markdown('<span class="forest-eyebrow">◇ HOW IT WORKS</span>', unsafe_allow_html=True)
st.markdown("<h2 style='font-size:32px; font-weight:600; margin:0 0 18px 0;'>From satellite pass to <span class='forest-accent'>ranger dispatch</span></h2>", unsafe_allow_html=True)
s1, s2, s3 = st.columns(3)
step_col = "#2cdab3" if dark else "#059669"
with s1:
    st.markdown(
        f'<div class="gl-card"><div style="display:flex; justify-content:space-between; align-items:center; color:{step_col}; font-family:\'JetBrains Mono\',monospace; font-size:11px; letter-spacing:0.16em; font-weight:600; margin-bottom:10px;"><span>STEP 01</span><span>→</span></div>'
        '<div class="gl-card-head" style="font-size:17px;">Ingest</div>'
        '<div class="gl-card-body">Query cloud-masked Sentinel-2 imagery across any Indian state, reserve, or custom bounding box.</div></div>',
        unsafe_allow_html=True
    )
with s2:
    st.markdown(
        f'<div class="gl-card"><div style="display:flex; justify-content:space-between; align-items:center; color:{step_col}; font-family:\'JetBrains Mono\',monospace; font-size:11px; letter-spacing:0.16em; font-weight:600; margin-bottom:10px;"><span>STEP 02</span><span>→</span></div>'
        '<div class="gl-card-head" style="font-size:17px;">Detect &amp; Screen</div>'
        '<div class="gl-card-body">Compute dNDVI canopy drops, vectorize disturbed patches, and intersect against WDPA sanctuary perimeters.</div></div>',
        unsafe_allow_html=True
    )
with s3:
    st.markdown(
        f'<div class="gl-card"><div style="display:flex; justify-content:space-between; align-items:center; color:{step_col}; font-family:\'JetBrains Mono\',monospace; font-size:11px; letter-spacing:0.16em; font-weight:600; margin-bottom:10px;"><span>STEP 03</span><span>✓</span></div>'
        '<div class="gl-card-head" style="font-size:17px;">Predict &amp; Prevent</div>'
        '<div class="gl-card-body">Score high-risk zones with Random Forest and rank inspection targets for ground ranger verification.</div></div>',
        unsafe_allow_html=True
    )

st.markdown("---")

# ==========================================
# 6. RECENT SURVEILLANCE RUNS
# ==========================================
st.markdown('<span class="forest-eyebrow">◇ SURVEILLANCE LOG</span>', unsafe_allow_html=True)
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
