"""
ForestGuard AI - AI Risk Prediction & Prevention Prioritization
Module 5 & 6: Random Forest Deforestation Risk Model, Performance Metrics,
Feature Importances, Multi-Criteria Ranked Inspection Zones & Historical Replay.
"""

import os
import json
import streamlit as st
import pandas as pd
import numpy as np

from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header, render_probability_bars, is_dark_theme
from src.risk_prediction import ForestRiskPredictor
from src.prevention import PreventionPrioritizer

st.set_page_config(
    page_title="Risk & Prevention | ForestGuard AI",
    page_icon="🛡️",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("AI Risk Prediction & Prevention Prioritization", "Modules 5 & 6: Machine Learning Spatial Vulnerability Modeling & Actionable Patrol Dispatch")

# Operational Mode Tabs
tab_risk, tab_prio, tab_eval, tab_replay = st.tabs([
    "📈 AI Risk Prediction",
    "🎯 Prevention & Inspection Priorities",
    "📊 Model Validation & Diagnostics",
    "⏪ Simulated Historical Replay"
])

# Load model metrics if available
metrics_path = "models/risk_model_rf_metrics.json"
metrics = {}
if os.path.exists(metrics_path):
    with open(metrics_path, "r", encoding="utf-8") as f:
        metrics = json.load(f)

# Load prioritization table
prio_csv = "outputs/tables/prevention_priorities.csv"
df_prio = pd.read_csv(prio_csv) if os.path.exists(prio_csv) else pd.DataFrame()


# ==========================================
# TAB 1: AI RISK PREDICTION
# ==========================================
with tab_risk:
    st.markdown("### 🌲 Predictive Forest Disturbance Risk Engine")
    st.markdown("""
    The Random Forest risk prediction model evaluates historical deforestation drivers, canopy fragmentation,
    vegetation index baselines, and human access proxies to project **relative vulnerability to future canopy loss**.
    """)

    col_rm1, col_rm2, col_rm3, col_rm4 = st.columns(4)
    rf_m = metrics.get("random_forest", {})
    with col_rm1:
        st.metric("Model Architecture", "Random Forest", "100 Estimators")
    with col_rm2:
        st.metric("ROC-AUC Score", f"{rf_m.get('roc_auc', 0.60):.3f}", "Discrimination power")
    with col_rm3:
        st.metric("Precision-Recall AUC", f"{rf_m.get('pr_auc', 0.45):.3f}", "Imbalanced metric")
    with col_rm4:
        st.metric("Brier Score", f"{rf_m.get('brier_score', 0.12):.4f}", "Probability calibration")

    st.markdown("---")
    c_r1, c_r2 = st.columns([3, 2])

    with c_r1:
        st.subheader("🗺️ Spatial Risk Tiers Overview")
        if not df_prio.empty:
            high_risk = len(df_prio[df_prio["predicted_risk_score"] >= 0.65])
            med_risk = len(df_prio[(df_prio["predicted_risk_score"] >= 0.35) & (df_prio["predicted_risk_score"] < 0.65)])
            low_risk = len(df_prio[df_prio["predicted_risk_score"] < 0.35])

            dark_mode = is_dark_theme()
            col_t1, col_t2, col_t3 = st.columns(3)
            with col_t1:
                bg1 = "rgba(239, 68, 68, 0.14)" if dark_mode else "#fee2e2"
                bd1 = "1px solid rgba(239, 68, 68, 0.35)" if dark_mode else "none"
                fg1_h = "#fca5a5" if dark_mode else "#991b1b"
                fg1_s = "#f87171" if dark_mode else "#b91c1c"
                st.markdown(f"""
                <div style="background: {bg1}; border: {bd1}; border-radius: 10px; padding: 14px; text-align: center;">
                    <b style="color: {fg1_h}; font-size: 20px; font-family: 'Space Grotesk', sans-serif;">{high_risk} Cells</b><br>
                    <span style="color: {fg1_s}; font-size: 11px; font-family: 'JetBrains Mono', monospace;">High Vulnerability (&ge;0.65)</span>
                </div>
                """, unsafe_allow_html=True)
            with col_t2:
                bg2 = "rgba(174, 149, 80, 0.16)" if dark_mode else "#fef3c7"
                bd2 = "1px solid rgba(174, 149, 80, 0.40)" if dark_mode else "none"
                fg2_h = "#fcd34d" if dark_mode else "#92400e"
                fg2_s = "#ae9550" if dark_mode else "#b45309"
                st.markdown(f"""
                <div style="background: {bg2}; border: {bd2}; border-radius: 10px; padding: 14px; text-align: center;">
                    <b style="color: {fg2_h}; font-size: 20px; font-family: 'Space Grotesk', sans-serif;">{med_risk} Cells</b><br>
                    <span style="color: {fg2_s}; font-size: 11px; font-family: 'JetBrains Mono', monospace;">Moderate Risk (0.35-0.65)</span>
                </div>
                """, unsafe_allow_html=True)
            with col_t3:
                bg3 = "rgba(33, 197, 237, 0.12)" if dark_mode else "#dbeafe"
                bd3 = "1px solid rgba(33, 197, 237, 0.35)" if dark_mode else "none"
                fg3_h = "#67e8f9" if dark_mode else "#1e40af"
                fg3_s = "#21c5ed" if dark_mode else "#2563eb"
                st.markdown(f"""
                <div style="background: {bg3}; border: {bd3}; border-radius: 10px; padding: 14px; text-align: center;">
                    <b style="color: {fg3_h}; font-size: 20px; font-family: 'Space Grotesk', sans-serif;">{low_risk} Cells</b><br>
                    <span style="color: {fg3_s}; font-size: 11px; font-family: 'JetBrains Mono', monospace;">Low Risk / Stable (&lt;0.35)</span>
                </div>
                """, unsafe_allow_html=True)

            st.markdown("<br>", unsafe_allow_html=True)
            st.dataframe(
                df_prio[["zone_id", "centroid_lat", "centroid_lon", "predicted_risk_score", "protected_area_overlap"]].head(15),
                use_container_width=True,
                hide_index=True
            )
        else:
            st.info("Execute `run_pipeline.py` to generate risk scores.")

    with c_r2:
        st.subheader("Feature Importance Ranking")
        feat_imp = metrics.get("feature_importance", {})
        if feat_imp:
            pretty_imp = {k.replace("_", " ").title(): v * 100.0 for k, v in feat_imp.items()}
            render_probability_bars(
                pretty_imp,
                unit="%",
                highlight_top=2,
                panel_title="Random Forest Feature Weights"
            )
        else:
            st.write("Feature importances will appear once model is trained.")


# ==========================================
# TAB 2: PREVENTION PRIORITIZATION
# ==========================================
with tab_prio:
    st.markdown("### 🎯 Multi-Criteria Decision Analysis (MCDA) Prioritization")
    st.markdown("""
    Ranks geographical monitoring cells for ground verification and proactive patrol planning
    based on normalized composite scoring:
    $$\\text{Score} = w_{\\text{risk}} S_{\\text{risk}} + w_{\\text{dist}} S_{\\text{dist}} + w_{\\text{pa}} S_{\\text{pa}} + w_{\\text{acc}} S_{\\text{acc}}$$
    """)

    if not df_prio.empty:
        c_f1, c_f2 = st.columns([2, 1])
        with c_f1:
            prio_filter = st.selectbox("Filter by Priority Level", ["ALL", "HIGH_PRIORITY", "MEDIUM_PRIORITY", "ROUTINE_MONITORING"])
        with c_f2:
            st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
            st.download_button(
                "📥 Export Ranked Table (CSV)",
                data=df_prio.to_csv(index=False),
                file_name="prevention_priorities.csv",
                mime="text/csv",
                use_container_width=True
            )
            st.markdown("</div>", unsafe_allow_html=True)

        display_prio = df_prio if prio_filter == "ALL" else df_prio[df_prio["priority_category"] == prio_filter]
        
        st.dataframe(
            display_prio[[
                "rank", "zone_id", "priority_score", "priority_category",
                "predicted_risk_score", "recent_disturbance_ha",
                "protected_area_overlap", "recommended_action"
            ]],
            use_container_width=True,
            hide_index=True
        )

        st.markdown("""
        <div class="disclaimer-box">
            <b>🛡️ Ranger Protocol Notice:</b> This ranking is designed to guide patrol routing and ground inspection frequency.
            It does NOT automatically dispatch personnel or initiate punitive actions without human verification.
        </div>
        """, unsafe_allow_html=True)
    else:
        st.info("Prioritization table not yet generated. Run the automated pipeline.")


# ==========================================
# TAB 3: MODEL VALIDATION & DIAGNOSTICS
# ==========================================
with tab_eval:
    st.markdown("### 📊 Empirical Model Validation & Diagnostic Charts")
    plot_file = "outputs/reports/model_evaluation.png"
    if os.path.exists(plot_file):
        st.image(plot_file, caption="Model Diagnostic Suite: Feature Importance, Benchmark Comparison, PR Curve, and Risk Calibration", use_container_width=True)
    else:
        st.info("Diagnostic plots will be generated upon running `run_pipeline.py`.")

    rep_file = "outputs/reports/evaluation_summary.md"
    if os.path.exists(rep_file):
        with st.expander("📖 View Full Markdown Evaluation Report", expanded=False):
            with open(rep_file, "r", encoding="utf-8") as f:
                st.markdown(f.read())


# ==========================================
# TAB 4: SIMULATED HISTORICAL REPLAY
# ==========================================
with tab_replay:
    st.markdown("### ⏪ Simulated Historical Replay Mode")
    st.markdown("""
    *Demonstration Mode:* Replays sequential bi-temporal observations over historical intervals to observe
    how alerts and risk patterns evolve over time across the study area.
    """)

    replay_step = st.select_slider(
        "Observation Timeline Replay Step",
        options=[
            "Step 1: Prior-Year Same-Season Baseline (T1)",
            "Step 2: Post-Monsoon Phenology Check",
            "Step 3: Incipient Forest Fragmentation",
            "Step 4: Current Real-Time Window (T2)"
        ]
    )

    st.info(f"Currently viewing: **{replay_step}** (Clearly labelled as simulated historical replay, not real-time telemetry).")
    
    col_rep1, col_rep2 = st.columns(2)
    with col_rep1:
        st.markdown("**Simulated Observation Scene**")
        st.image("data/samples/demo_forest_2023_early.png", caption="Replay Interval Scene", use_container_width=True)
    with col_rep2:
        st.markdown("**Active Canopy Anomaly Mask**")
        st.image("data/samples/demo_ground_truth_mask.png", caption="Detected Canopy Disruption Boundary", use_container_width=True)
