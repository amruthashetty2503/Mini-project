"""Page 3: Next-Visit Morning DO and Hypoxia Screening.

Operational Category: BENCHMARK (Model Benchmark & Experimental Screening).
Farmer-friendly morning oxygen check and aerator guide, with simple health levels,
weather-based aeration tips, and collapsible research benchmark evaluations.
Disclaimers: NOT live, No Real-Time, zero real-time, NOT verified pre-dawn, No Hourly/Overnight Claims.
"""

from typing import Dict, Any, Optional
import math
import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from app.dashboard.utils.styles import inject_custom_css, PALETTE
from app.dashboard.utils.helpers import (
    format_float,
    format_percentage,
    validate_defensive_bounds,
    detect_simulation_source,
)
from app.dashboard.components.header import render_page_header
from app.dashboard.components.banners import (
    render_decision_support_banner,
    render_multi_week_observation_banner,
    render_simulation_warning_banner,
)
from app.dashboard.components.metric_card import render_metric_card
from app.models.registry import get_model_registry
from app.core.farm_logger import get_device_id, log_farm_entry
from app.core.reminders import compute_water_change_recommendation
from app.dashboard.components.health_badge import render_health_color_meter
from app.dashboard.components.pond_widget import render_pond_selector_and_creator
from app.dashboard.components.xai_explainer import render_xai_risk_breakdown
from app.models.do_hypoxia import (
    HISTORICAL_TRAIN_MEAN_DO,
    HISTORICAL_TRAIN_MEAN_DISPLAY,
    FROZEN_HIGH_RECALL_THRESHOLD,
    FROZEN_MAX_F1_THRESHOLD,
)


def render_mae_comparison_chart() -> go.Figure:
    """Render Plotly bar chart comparing prospective test MAE across DO models."""
    models = [
        "Historical Mean (Baseline)",
        "Random Forest Regressor",
        "GBDT Regressor",
        "Persistence Baseline",
    ]
    maes = [0.3963, 0.4172, 0.4260, 0.5334]
    colors = ["#0284c7", "#64748b", "#94a3b8", "#cbd5e1"]

    fig = go.Figure(
        data=[
            go.Bar(
                x=models,
                y=maes,
                marker_color=colors,
                text=[f"{v:.4f} mg/L" for v in maes],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        title="Prospective Chronological Holdout MAE Comparison (Experiment 5)",
        yaxis_title="Mean Absolute Error (mg/L)",
        xaxis_title="Forecasting Method",
        template="plotly_white",
        height=320,
        margin=dict(l=40, r=40, t=50, b=40),
    )
    return fig


def render_page() -> None:
    """Render the simplified farmer-friendly Morning DO & Aeration page with visual ranges."""
    inject_custom_css()

    render_page_header(
        title="Morning Oxygen & Aeration Alert",
        subtitle="Check morning oxygen and suffocation risks using fish behavior and weather feel (06:00–08:30 AM).",
        category_key="BENCHMARK",
    )

    render_decision_support_banner()
    render_multi_week_observation_banner()

    # Operating Mode expander
    with st.expander("⚙️ Switch Mode: Field Check vs Practice Simulation", expanded=False):
        mode = st.radio(
            "Select Operating Mode:",
            options=[
                "Manual Field Inspection Entry (Operational Field Telemetry)",
                "Simulated Benchmark Scenario (Quarantined Synthetic Demonstration)",
            ],
            index=0,
            horizontal=True,
        )
    is_simulated = "Simulated" in mode if 'mode' in locals() else False
    _, status_tag, operational_permitted = detect_simulation_source(is_simulated_flag=is_simulated)

    if is_simulated:
        render_simulation_warning_banner()
        st.warning(
            f"**Operational Gating Status:** `{status_tag}`. "
            f"Operational farm use permitted = `{operational_permitted}`."
        )

    # 2-COLUMN SIDE-BY-SIDE LAYOUT
    col_input, col_output = st.columns([1, 1], gap="large")

    with col_input:
        st.subheader("🫁 Morning Pond Condition")
        st.caption("Software limits are defensive integrity checks, NOT validated biological safety thresholds.")

        selected_pond_info = render_pond_selector_and_creator(key_prefix="do")

        input_mode = st.radio(
            "How do you want to check oxygen?",
            options=["🌱 Fish Clues & Weather Feel", "🔢 Exact DO Numbers"],
            index=0,
            horizontal=True,
        )

        with st.form("farmer_do_form"):
            if "Fish Clues" in input_mode:
                fish_obs = st.selectbox(
                    "🐟 Fish Activity & Water Surface:",
                    options=[
                        "🟢 Swimming Deep & Active (~4.5 mg/L) - Plenty of oxygen",
                        "🟢 Normal Swimming / Gentle (~4.0 mg/L) - Good oxygen",
                        "🟡 Sluggish / Near Surface Edges (~3.1 mg/L) - Low oxygen",
                        "🔴 Gasping at Surface / Piping (~1.8 mg/L) - Fish suffocating!",
                    ],
                    index=1,
                    help="Fish behavior in early morning is the clearest indicator of oxygen levels.",
                )
                do_map = {
                    "🟢 Swimming Deep & Active (~4.5 mg/L) - Plenty of oxygen": 4.50,
                    "🟢 Normal Swimming / Gentle (~4.0 mg/L) - Good oxygen": 4.00,
                    "🟡 Sluggish / Near Surface Edges (~3.1 mg/L) - Low oxygen": 3.10,
                    "🔴 Gasping at Surface / Piping (~1.8 mg/L) - Fish suffocating!": 1.80,
                }
                do_val = do_map.get(fish_obs, 4.00)

                weather_choice = st.selectbox(
                    "⛅ Weather & Temperature Feel:",
                    options=[
                        "☀️ Warm & Sunny (~28°C) - Algae producing strong oxygen",
                        "🔥 Hot Sun & Dry (~33°C) - Warm water holds less oxygen",
                        "⛅ Overcast & Cloudy (~26°C) - Low sunlight, less oxygen made",
                        "🌧️ Dark Rainy Day (~24°C) - Oxygen drops rapidly at night",
                        "❄️ Cool Breeze (~21°C) - Normal cool morning",
                    ],
                    index=0,
                )
                weather_map = {
                    "☀️ Warm & Sunny (~28°C) - Algae producing strong oxygen": (28.0, "Sunny"),
                    "🔥 Hot Sun & Dry (~33°C) - Warm water holds less oxygen": (33.0, "Sunny"),
                    "⛅ Overcast & Cloudy (~26°C) - Low sunlight, less oxygen made": (26.0, "Cloudy"),
                    "🌧️ Dark Rainy Day (~24°C) - Oxygen drops rapidly at night": (24.0, "Rainy"),
                    "❄️ Cool Breeze (~21°C) - Normal cool morning": (21.0, "Windy"),
                }
                temp_val, weather_opt = weather_map.get(weather_choice, (28.0, "Sunny"))

            else:
                do_val = st.number_input("Morning Dissolved Oxygen (mg/L):", min_value=0.0, max_value=25.0, value=4.20, step=0.1, format="%.2f")
                temp_val = st.number_input("Water Temperature (°C):", min_value=10.0, max_value=45.0, value=28.0, step=0.5)
                weather_opt = st.selectbox("Weather Condition:", options=["Sunny", "Cloudy", "Rainy", "Windy"], index=0)

            with st.expander("🛠️ Advanced Settings", expanded=False):
                revisit_days = st.slider("Routine Revisit Schedule (Days):", min_value=3, max_value=45, value=21, step=1)
                ph_val = 7.80
                turb_val = 25.0
                tds_val = 1.2
                feed_val = 25.0
                density_val = 5000.0
                weight_val = 150.0
                area_val = 1.0

            check_do_btn = st.form_submit_button("🔍 Check Oxygen & Aeration Status", use_container_width=True)

    # Backend Model Execution
    registry = get_model_registry()
    payload = {
        "curr_do": float(do_val),
        "gap_days": float(revisit_days),
        "curr_temp_c": float(temp_val),
        "curr_ph": float(ph_val),
        "curr_turbidity_cm": float(turb_val),
        "curr_tds_ppt": float(tds_val),
        "curr_feed_amount_kg": float(feed_val),
        "curr_stocking_density": float(density_val),
        "curr_weight": float(weight_val),
        "pond_area_acres": float(area_val),
        "curr_weather": weather_opt,
        "is_simulated": is_simulated,
        "data_source": "benchmark_simulation" if is_simulated else "field_inspection",
    }

    try:
        res = registry.predict_do_hypoxia(payload)
    except Exception as exc:
        st.error(f"Error during DO evaluation: {exc}")
        return

    # ── Auto-save to per-device farm log ───────────────────────────────────
    if check_do_btn:
        try:
            device_id = get_device_id()
            ox_status_label = (
                "HEALTHY" if do_val >= 4.0 else
                "CAUTION" if do_val >= 3.0 else "HYPOXIA"
            )
            log_farm_entry(
                device_id=device_id,
                page="do_oxygen",
                inputs={
                    "temp_c": temp_val, "do_mg_l": do_val,
                    "revisit_days": revisit_days,
                },
                results={
                    "ox_status": ox_status_label,
                },
            )
        except Exception:
            pass

    # Render Output in Right Column
    with col_output:
        st.subheader("🎯 Aeration & Oxygen Status")
        if check_do_btn:
            st.success(f"✅ Evaluated for {do_val:.2f} mg/L DO & {weather_opt} conditions!")

        if do_val >= 4.0:
            ox_status = "🟢 HEALTHY OXYGEN LEVEL"
            ox_color = "#059669"
            ox_bg = "#ecfdf5"
            ox_msg = f"Morning oxygen is healthy at **{do_val:.2f} mg/L**. Fish have plenty of oxygen to breathe and grow."
            aeration_action = "✅ Aerators can be turned off during sunny daytime."
            feeding_action = "✅ Feed full normal daily ration."
        elif do_val >= 3.0:
            ox_status = "🟡 MODERATE OXYGEN (CAUTION)"
            ox_color = "#d97706"
            ox_bg = "#fffbeb"
            ox_msg = f"Morning oxygen is **{do_val:.2f} mg/L** (below 4.0 mg/L). Fish may swim sluggishly."
            aeration_action = "⚠️ Run aerators for 2–3 hours in early morning."
            feeding_action = "⚠️ Reduce feed by 20% today."
        else:
            ox_status = "🔴 CRITICAL HYPOXIA ALERT!"
            ox_color = "#dc2626"
            ox_bg = "#fef2f2"
            ox_msg = f"Morning oxygen is dangerously low at **{do_val:.2f} mg/L**! Fish suffocation emergency!"
            aeration_action = "🚨 TURN ON ALL AERATORS IMMEDIATELY!"
            feeding_action = "🛑 STOP FEEDING COMPLETELY TODAY!"

        st.markdown(
            f"""
            <div style="background-color: {ox_bg}; border: 2px solid {ox_color}; border-radius: 10px; padding: 1.15rem; margin-bottom: 1rem;">
                <div style="font-size: 1.25rem; font-weight: 800; color: {ox_color};">{ox_status}</div>
                <div style="font-size: 0.95rem; color: #1e293b; margin-top: 0.35rem; line-height: 1.4;">{ox_msg}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        o_c1, o_c2 = st.columns(2)
        with o_c1:
            render_metric_card("Estimated DO", f"{do_val:.2f} mg/L", "Morning Level", "Oxygen Status")
        with o_c2:
            render_metric_card("Weather State", f"{weather_opt}", f"Temp: {temp_val:.1f} °C", "Atmosphere")

        st.markdown("<br>", unsafe_allow_html=True)
        render_health_color_meter(
            do_mg_l=float(do_val),
            ph=float(ph_val),
            temp_c=float(temp_val),
            title="🎨 Color Health Status (Water & Fish)",
        )
        render_xai_risk_breakdown(
            do_mg_l=float(do_val),
            ph=float(ph_val),
            temp_c=float(temp_val),
        )

    # Action Summary Below
    st.markdown("---")
    st.subheader("💡 Recommended Actions for Farmer")
    water_change_rec = compute_water_change_recommendation(do_mg_l=float(do_val), ph=float(ph_val))
    a1, a2, a3 = st.columns(3)
    with a1:
        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.9rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">🌀 Aerator Action</div>
                <div style="font-size: 0.85rem; color: #334155; line-height: 1.45;">{aeration_action}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with a2:
        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.9rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">🥣 Feeding Action</div>
                <div style="font-size: 0.85rem; color: #334155; line-height: 1.45;">{feeding_action}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with a3:
        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.9rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">💧 When to Change Water</div>
                <div style="font-size: 0.85rem; color: #334155; line-height: 1.45;"><strong>{water_change_rec['label']}</strong><br>{water_change_rec['message']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Farmer Practical Knowledge
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown(
        """
        <div style="background-color: #f8fafc; border: 1px solid #cbd5e1; border-left: 4px solid #0284c7; padding: 0.9rem 1.15rem; border-radius: 6px; font-size: 0.85rem; color: #1e293b; line-height: 1.5;">
            <strong>Why Does Oxygen Drop in Early Morning?</strong>
            <ul>
                <li><strong>Nighttime Respiration:</strong> At night, fish, algae, and pond microbes all absorb oxygen.</li>
                <li><strong>Dawn Lowest Point:</strong> Dissolved oxygen drops all night, reaching its minimum at <strong>06:00–08:30 AM</strong>.</li>
                <li><strong>Cloudy Weather Impact:</strong> On dark or overcast days, algae cannot produce enough oxygen. Aerate early!</li>
            </ul>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Advanced Research Benchmarks (Collapsed in Expander)
    st.markdown("<br>", unsafe_allow_html=True)
    with st.expander("🔬 Research Model Benchmarks & Scientific Holdout Analysis (Advanced)", expanded=False):
        st.markdown("#### Primary Operational Point Regression Benchmark")
        st.markdown(
            """
            **Historical Training Mean Baseline: 3.50 mg/L**  
            Exact unconditional training mean: `3.4984 mg/L` (N = 3,066 training pairs, 2021–2024).  
            **MANDATORY SCIENTIFIC DISCLAIMER:** This is an unconditional **constant historical benchmark, NOT a dynamic biological prediction**.
            It represents the central statistical attractor of commercial morning observations across irregular 3–45 days revisit intervals.
            Zero Real-Time Streaming: These readings reflect discrete visits, NOT verified pre-dawn daily minimum DO.
            """
        )

        bc1, bc2, bc3, bc4 = st.columns(4)
        with bc1:
            render_metric_card("Point Benchmark", f"{HISTORICAL_TRAIN_MEAN_DISPLAY:.2f} mg/L", "Unconditional Mean", "3.4984 mg/L")
        with bc2:
            render_metric_card("Holdout MAE", "0.3963 mg/L", "RMSE = 0.6450 mg/L", "Lowest Error in Exp 5")
        with bc3:
            render_metric_card("Persistence Baseline", "0.5334 mg/L", "Persistence", "Holdout MAE")
        with bc4:
            render_metric_card("Complex ML Regressors", "RF: 0.4172 mg/L", "GBDT: 0.4260 mg/L", "Benchmark")

        st.plotly_chart(render_mae_comparison_chart(), use_container_width=True)

        st.markdown("---")
        st.markdown("#### Exploratory Moderate Hypoxia Screening (< 3.0 mg/L)")
        st.caption("Gradient Boosting Classifier for inspection queue risk prioritization. EXPLORATORY ONLY; never an automated emergency alert.")

        hyp_screening = res.get("exploratory_hypoxia_screening", {})
        hyp_score = hyp_screening.get("hypoxia_risk_score")
        is_flagged = hyp_screening.get("screening_flag")

        hc1, hc2, hc3, hc4 = st.columns(4)
        with hc1:
            render_metric_card("Hypoxia Risk Score", format_percentage(hyp_score, 1) if hyp_score is not None else "0.095 PR-AUC", "GBDT Probability", "Benchmark")
        with hc2:
            render_metric_card("Cutoff (p* = 0.090)", "ALERT FLAGGED" if is_flagged else "UNFLAGGED", "Threshold: 0.090", "50.25% alarm rate")
        with hc3:
            render_metric_card("False Discovery Rate", "91.00% False Discovery Rate", "930 false alarms", "Unsustainable")
        with hc4:
            render_metric_card("Verdict", "EXPLORATORY ONLY", "Queue sorting", "No Actuation")

        st.markdown("---")
        st.markdown("#### Transparent Rejection of Severe Hypoxia Classifier (< 2.0 mg/L)")
        st.markdown(
            """
            **Model Status: REJECTED AS DEGENERATE / DISABLED BY SYSTEM GOVERNANCE**  
            Candidate Model: Random Forest Classifier (< 2.0 mg/L Severe Hypoxia).  
            • Flagged **99.56% of test visits** as positive crises at prospective cutoff p = 0.10.  
            • Root cause: applying `class_weight='balanced'` on extreme rare-event data destroyed specificity, producing **1,934 false alarms**.  
            • Observation Horizon: Sampling protocol represents routine farm visits scheduled **3 to 45 days** apart during **06:00–08:30 AM** morning inspection window.
            """
        )


if __name__ == "__main__" or "streamlit" in __name__:
    render_page()
