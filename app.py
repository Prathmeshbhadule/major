"""
ForestWatch AI - Main Application Entrypoint
AI-Based System for Illegal Deforestation Detection, Risk Prediction, and Prevention
"""

import streamlit as st
from modules.ui_common import apply_custom_theme, init_session_state, render_sidebar, render_header

st.set_page_config(
    page_title="ForestWatch AI - Forest Monitoring",
    page_icon="🌲",
    layout="wide",
    initial_sidebar_state="expanded"
)

apply_custom_theme()
init_session_state()
render_sidebar()

# Automatically redirect to 1_Dashboard.py or render home dashboard
try:
    st.switch_page("pages/1_Dashboard.py")
except Exception:
    # If switch_page is not available or direct run, show welcome banner
    render_header("ForestWatch AI", "AI-Based Illegal Deforestation Detection, Risk Prediction & Prevention")
    st.info("Navigate to the **Dashboard** or **Satellite Data** from the sidebar to begin monitoring.")
