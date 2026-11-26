"""Fish Farm Smart Assistant - Precision Aquaculture System.

Farmer-friendly Decision Support Dashboard.
Provides simple, clear water quality checks, morning oxygen alerts, and daily feeding advice.
"""

import sys
from pathlib import Path
import streamlit as st

# Ensure repository root is on Python module search path
repo_root = Path(__file__).resolve().parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from app.dashboard.utils.styles import inject_custom_css
from app.dashboard.components.reminder_widget import render_sidebar_due_alerts

# Application Page Configuration
st.set_page_config(
    page_title="Fish Farm Smart Assistant",
    page_icon="🐟",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject Global Aesthetic Styling
inject_custom_css()

# Define Farmer-Friendly Navigation Structure
pages = {
    "🚜 Daily Farm Tools": [
        st.Page(
            "app/dashboard/pages/01_Overview.py",
            title="Pond Health Overview",
            icon="🏠",
            default=True,
        ),
        st.Page(
            "app/dashboard/pages/02_Water_Quality_Toxicity.py",
            title="Water Quality & Safety Check",
            icon="🧪",
        ),
        st.Page(
            "app/dashboard/pages/03_Next_Visit_DO_Hypoxia.py",
            title="Morning Oxygen & Aeration Alert",
            icon="🫁",
        ),
        st.Page(
            "app/dashboard/pages/04_Growth_Feeding_Advisor.py",
            title="Daily Feeding & Growth Guide",
            icon="🐟",
        ),
        st.Page(
            "app/dashboard/pages/05_Historical_Data_Explorer.py",
            title="Pond History & Past Logs",
            icon="📋",
        ),
        st.Page(
            "app/dashboard/pages/06_My_Farm_Logs.py",
            title="My Farm Logs",
            icon="📒",
        ),
    ],
}

# NOTE: Advanced pages exist on disk but are not shown in farmer navigation:
# app/dashboard/pages/06_Simulation_Sandbox.py  (What-If Simulator - hidden)
# app/dashboard/pages/07_Model_Registry_Governance.py  (Technical Specs - hidden)

# Render Sidebar Branding
with st.sidebar:
    st.markdown(
        """
        <div style="padding: 0.5rem 0 1rem 0; border-bottom: 1px solid #cbd5e1; margin-bottom: 0.75rem;">
            <div style="font-size: 1.25rem; font-weight: 800; color: #0c2340; display: flex; align-items: center; gap: 0.5rem;">
                🐟 Fish Farm Assistant
            </div>
            <div style="font-size: 0.82rem; font-weight: 600; color: #0d5c75; margin-top: 0.2rem;">
                Smart Water Health & Daily Feeding Guide
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Quick Farmer Help Tip Box
    st.markdown(
        """
        <div style="background-color: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 8px; padding: 0.65rem 0.85rem; margin-bottom: 1rem; font-size: 0.8rem; color: #065f46; line-height: 1.4;">
            <strong>🌱 Quick Farmer Tip:</strong><br>
            Always test morning water between <strong>06:00–08:30 AM</strong> when oxygen levels are lowest. Turn on aerators if oxygen is below 3.0 mg/L!
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_sidebar_due_alerts()

# Execute Multi-Page Navigation
nav = st.navigation(pages)
nav.run()

# Sidebar Footer Disclaimers
with st.sidebar:
    st.markdown("---")
    st.markdown(
        """
        <div style="font-size: 0.75rem; color: #334155; line-height: 1.45; font-weight: 500;">
            <strong style="color: #0c2340;">ℹ️ Farmer Guidance Note:</strong><br>
            • Decision-support tool for farmers (<code>is_automatic_control = False</code>)<br>
            • Sampling interval: 3–45 days (routine visits)<br>
            • Morning observations: 06:00–08:30 AM<br>
            • No continuous real-time or overnight minimum DO claims<br>
            • Read-only models • No runtime retraining
        </div>
        """,
        unsafe_allow_html=True,
    )

