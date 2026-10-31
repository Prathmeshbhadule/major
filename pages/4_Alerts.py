"""
ForestWatch AI - Alert Management Console
Module 3: Threshold-Based Deforestation Alerts, Severity Classification,
Status Verification Workflow, and SQLite Persistence.
"""

import streamlit as st
import pandas as pd

from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header
from modules.alert_generation import list_alerts, review_alert
from modules.report_generation import generate_alerts_csv

st.set_page_config(
    page_title="Alerts | ForestWatch AI",
    page_icon="🔔",
    layout="wide"
)

apply_custom_theme()
init_session_state()
render_sidebar()
render_header("Forest Disturbance Alert Management", "Module 3: Autonomous Anomaly Notifications & Ranger Verification Protocol")

# 1. Alert Summary KPIs
all_alerts = list_alerts(limit=500)
high_alerts = [a for a in all_alerts if a.get("severity") == "HIGH"]
med_alerts = [a for a in all_alerts if a.get("severity") == "MEDIUM"]
low_alerts = [a for a in all_alerts if a.get("severity") == "LOW"]
active_alerts = [a for a in all_alerts if a.get("verification_status") in ("PENDING", "UNDER_REVIEW")]

col_k1, col_k2, col_k3, col_k4 = st.columns(4)
with col_k1:
    st.metric("Total Generated Alerts", len(all_alerts))
with col_k2:
    st.metric("Active / Pending Review", len(active_alerts), delta=f"{len(active_alerts)} unverified", delta_color="inverse")
with col_k3:
    st.metric("High Severity Incidents", len(high_alerts), delta="Priority dispatch", delta_color="inverse")
with col_k4:
    st.metric("Medium / Low Anomalies", f"{len(med_alerts)} Med / {len(low_alerts)} Low")

st.markdown("---")

# 2. Filters & Search
c_fil1, c_fil2, c_fil3 = st.columns([2, 2, 2])
with c_fil1:
    sev_filter = st.selectbox("Filter by Severity", ["ALL", "HIGH", "MEDIUM", "LOW"])
with c_fil2:
    status_filter = st.selectbox(
        "Filter by Verification Status",
        ["ALL", "PENDING", "UNDER_REVIEW", "VERIFIED_LEGAL", "CONFIRMED_ANOMALY", "FALSE_POSITIVE"]
    )
with c_fil3:
    st.markdown("<div style='padding-top: 28px;'>", unsafe_allow_html=True)
    csv_data = generate_alerts_csv(all_alerts)
    st.download_button(
        "📥 Export All Alerts (CSV)",
        data=csv_data,
        file_name="forestwatch_alerts.csv",
        mime="text/csv",
        use_container_width=True
    )
    st.markdown("</div>", unsafe_allow_html=True)

# Fetch filtered list
filtered_alerts = list_alerts(
    severity=sev_filter if sev_filter != "ALL" else None,
    status=status_filter if status_filter != "ALL" else None
)

# 3. Alerts Table
st.subheader("📋 Alert Incident Registry")
if filtered_alerts:
    df = pd.DataFrame(filtered_alerts)
    
    # Format columns for display
    display_cols = [
        "alert_id", "region_name", "severity", "change_percentage",
        "affected_area_ha", "verification_status", "detection_date"
    ]
    df_display = df[display_cols].copy()
    df_display.columns = [
        "Alert ID", "Region", "Severity", "Canopy Loss %",
        "Estimated Area (ha)", "Verification Status", "Detection Date"
    ]
    df_display["Canopy Loss %"] = df_display["Canopy Loss %"].apply(lambda v: f"{v:.2f}%")
    df_display["Estimated Area (ha)"] = df_display["Estimated Area (ha)"].apply(
        lambda v: f"{v:.2f} ha" if pd.notnull(v) else "Georeferenced area unavailable"
    )

    st.dataframe(df_display, use_container_width=True, hide_index=True)

    st.markdown("---")

    # 4. Interactive Alert Inspector & Status Updater
    st.subheader("🔍 Inspect & Update Alert Verification Status")
    alert_ids = [a["alert_id"] for a in filtered_alerts]
    selected_id = st.selectbox("Select Alert to Inspect / Review", alert_ids)
    
    selected_alert = next((a for a in filtered_alerts if a["alert_id"] == selected_id), None)
    if selected_alert:
        c_det1, c_det2 = st.columns([3, 2])
        
        with c_det1:
            sev = selected_alert.get("severity", "LOW")
            sev_color = "#dc2626" if sev == "HIGH" else ("#d97706" if sev == "MEDIUM" else "#2563eb")
            
            st.markdown(f"""
            <div style="background: white; border-left: 5px solid {sev_color}; border-radius: 6px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.06);">
                <h4 style="margin: 0 0 6px 0; color: #1e293b;">Incident: {selected_alert['alert_id']} ({sev} Severity)</h4>
                <p style="margin: 4px 0;"><b>Region:</b> {selected_alert['region_name']}</p>
                <p style="margin: 4px 0;"><b>Comparison Period:</b> {selected_alert['comparison_period']}</p>
                <p style="margin: 4px 0;"><b>Detected Canopy Loss:</b> {selected_alert['change_percentage']:.2f}%</p>
                <p style="margin: 4px 0;"><b>Affected Area:</b> {f"{selected_alert['affected_area_ha']:.2f} ha" if selected_alert.get('affected_area_ha') else 'Geographic area unavailable'}</p>
                <p style="margin: 6px 0;"><b>Reason for Trigger:</b><br><span style="color: #475569;">{selected_alert['reason']}</span></p>
                <p style="margin: 6px 0;"><b>Recommended Follow-Up Action:</b><br><span style="color: #1b5e20; font-weight: 500;">{selected_alert['recommended_action']}</span></p>
                <p style="margin: 4px 0; font-size: 12px; color: #94a3b8;">Logged at: {selected_alert['created_at']}</p>
            </div>
            """, unsafe_allow_html=True)

        with c_det2:
            st.markdown("#### Change Status")
            current_status = selected_alert.get("verification_status", "PENDING")
            st.write(f"Current Status: **{current_status}**")
            
            new_status = st.selectbox(
                "Update Verification Status",
                ["PENDING", "UNDER_REVIEW", "VERIFIED_LEGAL", "CONFIRMED_ANOMALY", "FALSE_POSITIVE"],
                index=["PENDING", "UNDER_REVIEW", "VERIFIED_LEGAL", "CONFIRMED_ANOMALY", "FALSE_POSITIVE"].index(current_status)
            )

            if st.button("💾 Save Status Update", type="primary", use_container_width=True):
                success = review_alert(selected_id, new_status)
                if success:
                    st.success(f"Alert {selected_id} updated to '{new_status}'!")
                    st.rerun()
                else:
                    st.error("Failed to update alert in SQLite database.")
else:
    st.info("ℹ️ No alerts match the selected filters. Change detection results will appear here when disturbance exceeds alert thresholds.")
