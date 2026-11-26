"""Page 2: Water Quality Chemistry & Experimental Toxicity Screening.

Operational Category: EXPERIMENTAL (Emerson Equilibrium Chemistry & Experimental Screening Models).
Farmer-friendly water quality check providing simple green/yellow/red water safety verdicts,
practical feeding/aeration action steps, and collapsible advanced research models.
Disclaimers: NOT live, No Real-Time, zero real-time, NOT verified pre-dawn, No Hourly/Overnight Claims.
"""

from typing import Dict, Any, Optional
import math
import pandas as pd
import streamlit as st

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
from app.core.chemistry import (
    calculate_pka,
    calculate_unionized_fraction,
    calculate_nh3_from_tan_n,
    calculate_nh3_from_tan_nh3,
)
from app.models.registry import get_model_registry
from app.core.farm_logger import get_device_id, log_farm_entry
from app.core.reminders import compute_water_change_recommendation
from app.dashboard.components.health_badge import render_health_color_meter
from app.dashboard.components.pond_widget import render_pond_selector_and_creator
from app.dashboard.components.xai_explainer import render_xai_risk_breakdown


def classify_ammonia_toxicity(nh3_mg_l: Optional[float]) -> Dict[str, str]:
    """Provisional heuristic tier classification for un-ionized ammonia (NH3).

    NOTE: Unverified operational heuristic, NOT a certified biological standard.
    """
    if nh3_mg_l is None or (isinstance(nh3_mg_l, float) and (math.isnan(nh3_mg_l) or math.isinf(nh3_mg_l))):
        return {"tier": "UNKNOWN", "provisional_action": "Missing / Invalid Input"}
    if nh3_mg_l >= 0.20:
        return {"tier": "EXTREME", "provisional_action": "Emergency Inspection / Aeration"}
    if nh3_mg_l >= 0.10:
        return {"tier": "CRITICAL", "provisional_action": "Cease Feeding / Aerate"}
    if nh3_mg_l >= 0.05:
        return {"tier": "ELEVATED", "provisional_action": "Reduce Feed 50% / Monitor"}
    if nh3_mg_l >= 0.02:
        return {"tier": "CAUTION", "provisional_action": "Routine Monitoring"}
    return {"tier": "OPTIMAL", "provisional_action": "Normal Operation"}


def render_page() -> None:
    """Render the simplified farmer-friendly Water Quality page with visual ranges and side-by-side results."""
    inject_custom_css()

    render_page_header(
        title="Water Quality & Safety Check",
        subtitle="Quickly check your pond water health using simple weather feel and water clues.",
        category_key="EXPERIMENTAL",
    )

    render_decision_support_banner()
    render_multi_week_observation_banner()

    # Practice mode option neatly tucked away
    with st.expander("⚙️ Switch Mode: Field Check vs Practice Simulation", expanded=False):
        mode = st.radio(
            "Select Operating Mode:",
            options=["Manual Field Inspection Entry (Operational)", "Simulated Benchmark Scenario (Demonstration Only)"],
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

    # 2-COLUMN SIDE-BY-SIDE LAYOUT: Left = Inputs, Right = Instant Output / Verdict
    col_input, col_output = st.columns([1, 1], gap="large")

    with col_input:
        st.subheader("📝 Pond Condition Check")
        st.caption("Software bounds are defensive integrity checks, NOT validated biological safety thresholds.")

        selected_pond_info = render_pond_selector_and_creator(key_prefix="wq")

        # Input Mode Selector: Easy Farmer Visual Clues vs Exact Numbers
        input_mode = st.radio(
            "How do you want to enter measurements?",
            options=["🌱 Farmer Friendly (Weather & Visual Clues)", "🔢 Exact Numbers (Lab / Digital Probes)"],
            index=0,
            horizontal=True,
        )

        with st.form("farmer_water_check_form"):
            if "Farmer Friendly" in input_mode:
                temp_choice = st.selectbox(
                    "🌡️ Water Feel & Weather Temperature:",
                    options=[
                        "☀️ Warm & Sunny (~28°C) - Typical good day",
                        "🔥 Very Hot Sun (~33°C) - Mid-day heatwave",
                        "🌡️ Hot & Humid (~31°C) - Warm afternoon",
                        "⛅ Mild & Pleasant (~26°C) - Comfortable breeze",
                        "❄️ Cool Morning (~22°C) - Early dawn / Winter",
                    ],
                    index=0,
                    help="Select how the water and weather feel today.",
                )
                temp_map = {
                    "☀️ Warm & Sunny (~28°C) - Typical good day": 28.0,
                    "🔥 Very Hot Sun (~33°C) - Mid-day heatwave": 33.0,
                    "🌡️ Hot & Humid (~31°C) - Warm afternoon": 31.0,
                    "⛅ Mild & Pleasant (~26°C) - Comfortable breeze": 26.0,
                    "❄️ Cool Morning (~22°C) - Early dawn / Winter": 22.0,
                }
                temp_val = temp_map.get(temp_choice, 28.0)

                ph_choice = st.selectbox(
                    "💧 Water Color & Appearance (Acidity):",
                    options=[
                        "🟢 Light Green / Tea Color (pH ~7.8) - Healthy & balanced",
                        "🟡 Pale Brownish / Murky (pH ~6.8) - Acidic / Needs lime",
                        "🔵 Thick Dark Green Bloom (pH ~8.6) - Alkaline algae bloom",
                        "⚪ Clear & Transparent (pH ~7.2) - Normal clear water",
                    ],
                    index=0,
                    help="Pond water color reflects phytoplankton activity and acidity (pH).",
                )
                ph_map = {
                    "🟢 Light Green / Tea Color (pH ~7.8) - Healthy & balanced": 7.80,
                    "🟡 Pale Brownish / Murky (pH ~6.8) - Acidic / Needs lime": 6.80,
                    "🔵 Thick Dark Green Bloom (pH ~8.6) - Alkaline algae bloom": 8.60,
                    "⚪ Clear & Transparent (pH ~7.2) - Normal clear water": 7.20,
                }
                ph_val = ph_map.get(ph_choice, 7.80)

                tan_choice = st.selectbox(
                    "🧪 Ammonia Test Kit Strip Color:",
                    options=[
                        "🟡 Light Green Strip (~0.50 mg/L) - Normal / Low ammonia",
                        "🟢 Pale Yellow Strip (~0.20 mg/L) - Very safe / Clean",
                        "🟠 Medium Green Strip (~1.00 mg/L) - Elevated / Watch feeding",
                        "🔴 Dark Blue/Green Strip (~2.00 mg/L) - DANGER / Ammonia spike!",
                    ],
                    index=0,
                    help="Test-kit graduation note: 2.0 mg/L TAN represents a chemical test-kit graduation mark, NOT a validated biological toxicity threshold.",
                )
                tan_map = {
                    "🟡 Light Green Strip (~0.50 mg/L) - Normal / Low ammonia": 0.50,
                    "🟢 Pale Yellow Strip (~0.20 mg/L) - Very safe / Clean": 0.20,
                    "🟠 Medium Green Strip (~1.00 mg/L) - Elevated / Watch feeding": 1.00,
                    "🔴 Dark Blue/Green Strip (~2.00 mg/L) - DANGER / Ammonia spike!": 2.00,
                }
                tan_val = tan_map.get(tan_choice, 0.50)

                do_choice = st.selectbox(
                    "🫁 Fish Behavior & Morning Oxygen:",
                    options=[
                        "🟢 Active & Swimming Deep (~4.5 mg/L) - Healthy oxygen",
                        "🟡 Slow Feeding / Swimming Near Edges (~3.2 mg/L) - Low oxygen",
                        "🔴 Gasping at Surface / Piping (~1.8 mg/L) - Emergency hypoxia!",
                    ],
                    index=0,
                    help="Fish behavior in early morning is the clearest indicator of oxygen levels.",
                )
                do_map = {
                    "🟢 Active & Swimming Deep (~4.5 mg/L) - Healthy oxygen": 4.50,
                    "🟡 Slow Feeding / Swimming Near Edges (~3.2 mg/L) - Low oxygen": 3.20,
                    "🔴 Gasping at Surface / Piping (~1.8 mg/L) - Emergency hypoxia!": 1.80,
                }
                do_val = do_map.get(do_choice, 4.50)

            else:
                # Exact Number Mode
                in_c1, in_c2 = st.columns(2)
                with in_c1:
                    temp_val = st.number_input("Water Temperature (°C):", min_value=10.0, max_value=45.0, value=28.0, step=0.5, format="%.1f")
                    ph_val = st.number_input("Water pH:", min_value=0.0, max_value=14.0, value=7.80, step=0.05, format="%.2f")
                with in_c2:
                    tan_val = st.number_input("Ammonia from Test Kit (mg/L):", min_value=0.0, max_value=20.0, value=0.50, step=0.05, format="%.2f")
                    do_val = st.number_input("Dissolved Oxygen (DO mg/L):", min_value=0.0, max_value=25.0, value=4.50, step=0.1, format="%.2f")

            with st.expander("🛠️ Advanced Settings (Test Kit Basis & Revisit Days)", expanded=False):
                tan_basis = st.selectbox(
                    "Chemical Basis:",
                    options=["TAN-N (Ammonia-Nitrogen, NH3-N)", "TAN-NH3 (Molecular Ammonia)"],
                    index=0,
                    help="TAN-N applies molecular weight conversion factor 17.031 / 14.007 = 1.2159.",
                )
                revisit_days = st.slider("Pond Revisit Horizon (Days):", min_value=3, max_value=45, value=21, step=1)
                turb_val = None
                tds_val = None

            check_btn = st.form_submit_button("🔍 Check Pond Water Health", use_container_width=True)

    # Perform Calculations
    pka = calculate_pka(temp_val)
    f_pct = calculate_unionized_fraction(ph_val, temp_val)
    if "TAN-N" in tan_basis:
        nh3_calc = calculate_nh3_from_tan_n(tan_val, ph_val, temp_val, round_digits=5)
        mw_applied = True
    else:
        nh3_calc = calculate_nh3_from_tan_nh3(tan_val, ph_val, temp_val, round_digits=5)
        mw_applied = False

    toxicity_info = classify_ammonia_toxicity(nh3_calc)
    nh3_tier = toxicity_info.get("tier", "UNKNOWN")
    nh3_action = toxicity_info.get("provisional_action", "N/A")

    # ── Auto-save this check to per-device farm log ─────────────────────────
    if check_btn:
        try:
            device_id = get_device_id()
            log_farm_entry(
                device_id=device_id,
                page="water_quality",
                inputs={
                    "temp_c": temp_val, "ph": ph_val,
                    "do_mg_l": do_val, "tan_mg_l": tan_val,
                    "revisit_days": revisit_days,
                },
                results={
                    "nh3_mg_l": nh3_calc,
                    "nh3_tier": nh3_tier,
                },
            )
        except Exception:
            pass  # Never block the UI for logging errors

    # Render Output into the Right Column
    with col_output:
        st.subheader("🎯 Water Safety Verdict")
        if check_btn:
            st.success(f"✅ Analysis Complete for {temp_val:.1f}°C water & pH {ph_val:.2f}!")

        if nh3_tier in ["OPTIMAL"]:
            v_color = "#059669"
            v_bg = "#ecfdf5"
            v_title = "🟢 WATER IS SAFE & HEALTHY"
            v_msg = f"Toxic ammonia is very low ({nh3_calc:.4f} mg/L). Fish are comfortable and will feed actively."
            action_feed = "✅ Feed full normal daily ration."
            action_aerate = "✅ Normal routine aeration (early dawn if needed)."
            action_water = "✅ Water parameters are balanced. Maintain routine schedule."
        elif nh3_tier in ["CAUTION", "ELEVATED"]:
            v_color = "#d97706"
            v_bg = "#fffbeb"
            v_title = "🟡 CAUTION: MILD AMMONIA DETECTED"
            v_msg = f"Toxic ammonia is elevated at {nh3_calc:.4f} mg/L. Hot water and high pH increase ammonia risk."
            action_feed = "⚠️ Cut feeding by 50% today to avoid waste buildup."
            action_aerate = "⚠️ Run aerators for 2–3 hours to circulate water."
            action_water = "⚠️ Check water pH. Avoid liming if pH is above 8.0."
        else:
            v_color = "#dc2626"
            v_bg = "#fef2f2"
            v_title = "🔴 DANGER: CRITICAL TOXIC AMMONIA!"
            v_msg = f"Toxic ammonia is dangerously high at {nh3_calc:.4f} mg/L! High mortality danger."
            action_feed = "🛑 STOP ALL FEEDING IMMEDIATELY!"
            action_aerate = "🚨 Turn on all paddlewheel aerators to keep oxygen high."
            action_water = "🚨 Do a 15–25% water exchange if safe freshwater is available."

        st.markdown(
            f"""
            <div style="background-color: {v_bg}; border: 2px solid {v_color}; border-radius: 10px; padding: 1.15rem; margin-bottom: 1rem;">
                <div style="font-size: 1.25rem; font-weight: 800; color: {v_color};">{v_title}</div>
                <div style="font-size: 0.95rem; color: #1e293b; margin-top: 0.35rem; line-height: 1.4;">{v_msg}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        res_c1, res_c2 = st.columns(2)
        with res_c1:
            render_metric_card("Toxic Ammonia (NH3)", f"{nh3_calc:.4f} mg/L", "Safe limit: < 0.05 mg/L", "Calculated")
            render_metric_card("Morning Oxygen", f"{do_val:.2f} mg/L", "Safe: > 3.5 mg/L", "DO Level")
        with res_c2:
            render_metric_card("Status Tier", nh3_tier, nh3_action, "Classification")
            render_metric_card("Water Condition", f"{temp_val:.1f} °C", f"Water pH: {ph_val:.2f}", "Pond State")

        st.markdown("<br>", unsafe_allow_html=True)
        render_health_color_meter(
            do_mg_l=float(do_val),
            nh3_mg_l=float(nh3_calc),
            ph=float(ph_val),
            temp_c=float(temp_val),
            title="🎨 Color Health Status (Water & Fish)",
        )
        render_xai_risk_breakdown(
            do_mg_l=float(do_val),
            nh3_mg_l=float(nh3_calc),
            ph=float(ph_val),
            temp_c=float(temp_val),
        )

    # Full Width Action Guide Below the 2 Columns
    st.markdown("---")
    st.subheader("💡 Recommended Actions for Farmer")
    water_change_rec = compute_water_change_recommendation(
        nh3_mg_l=float(nh3_calc), do_mg_l=float(do_val), ph=float(ph_val)
    )
    act_c1, act_c2, act_c3 = st.columns(3)
    with act_c1:
        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.85rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">🥣 Feeding Advice</div>
                <div style="font-size: 0.85rem; color: #334155; line-height: 1.4;">{action_feed}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with act_c2:
        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.85rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">🌀 Aerator Management</div>
                <div style="font-size: 0.85rem; color: #334155; line-height: 1.4;">{action_aerate}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with act_c3:
        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.85rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">💧 When to Change Water</div>
                <div style="font-size: 0.85rem; color: #334155; line-height: 1.4;"><strong>{water_change_rec['label']}</strong><br>{water_change_rec['message']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Advanced Models & Formulas (Tucked away neatly in expander for researchers/tests)
    st.markdown("<br>", unsafe_allow_html=True)
    with st.expander("🔬 View Detailed Chemistry & Machine Learning Models (Advanced / Agronomist)", expanded=False):
        st.markdown("#### Emerson (1975) Aqueous Ammonia Dissociation Chemistry")
        st.caption(f"Chemical equilibrium fraction: pKa = {pka:.3f} at {temp_val:.1f} °C, un-ionized fraction = {format_percentage(f_pct, 2)}.")
        st.markdown(
            f"""
            • Molecular weight conversion factor: <code>{'17.031 / 14.007' if mw_applied else 'Not applied (molecular NH3)'}</code><br>
            • <strong>Test-Kit Note:</strong> The value <strong>2.0 mg/L TAN</strong> represents a chemical test-kit graduation mark, NOT a validated biological toxicity threshold.
            """,
            unsafe_allow_html=True,
        )

        st.markdown("---")
        st.markdown("#### Experimental Machine Learning Screening Models")
        st.caption("All models below are experimental research screening proxies. They are NOT certified laboratory assays or emergency alarms.")

        registry = get_model_registry()

        # Exp 1
        st.markdown("##### Experiment 1: Ammonia Soft-Sensor Proxy (Random Forest)")
        exp1_payload = {
            "dissolved_oxygen_mg_l": do_val,
            "ph": ph_val,
            "temp_c": temp_val,
            "turbidity_cm": 25.0,
            "tds_ppt": 1.2,
        }
        try:
            exp1_res = registry.predict_ammonia_soft_sensor(exp1_payload)
            exp1_nh3 = exp1_res.get("estimated_nh3_mg_l", float("nan"))
        except Exception:
            exp1_nh3 = float("nan")

        st.markdown(f"**Estimated NH3 from Soft-Sensor:** `{exp1_nh3:.4f} mg/L`")
        st.warning(
            "⚠️ **MANDATORY SCIENTIFIC LIMITATION NOTICE:** "
            "The Random Forest soft-sensor demonstrates severe underprediction at elevated toxic ammonia levels: "
            "• Actual NH3 >= 0.05 mg/L: **79.59% underpredicted** (N = 98). "
            "• Actual NH3 >= 0.10 mg/L: **100.00% underpredicted** (N = 33). "
            "• Prohibition: This soft-sensor must **NEVER be used as an independent safety alarm** or aeration actuator."
        )

        # Exp 2
        st.markdown("##### Experiment 2: Fish Mortality Diagnostic (Balanced Logistic Regression)")
        exp2_payload = {
            "dissolved_oxygen_mg_l": do_val,
            "ph": ph_val,
            "temp_c": temp_val,
            "turbidity_cm": 25.0,
            "tds_ppt": 1.2,
        }
        try:
            exp2_res = registry.predict_mortality_diagnostic(exp2_payload)
            exp2_score = exp2_res.get("mortality_risk_score", float("nan"))
        except Exception:
            exp2_score = float("nan")

        st.markdown(f"**Mortality Risk Score:** `{format_percentage(exp2_score, 1)}`")
        st.info(
            "ℹ️ **DIAGNOSTIC ADVISORY LIMITATION:** Evaluates concurrent statistical association between environmental water conditions and mortality events: "
            "• Extreme class imbalance: test prevalence is only **1.69%** (44 / 2,607 records). "
            "• Low precision: **3.81%** (produces **227 false alarms** out of 236 alerts on chronological holdout). "
            "• Advisory Only: Do NOT use this model for automated alarm dispatch."
        )

        # Exp 3
        st.markdown("##### Experiment 3: Next-Visit Ammonia Toxicity Risk (Random Forest Prognostic)")
        exp3_payload = {
            "curr_do": do_val,
            "curr_ph": ph_val,
            "curr_temp": temp_val,
            "curr_turbidity": 25.0,
            "curr_tds": 1.2,
            "gap_days": revisit_days,
        }
        try:
            exp3_res = registry.predict_next_visit_ammonia_risk(exp3_payload)
            exp3_score = exp3_res.get("next_visit_risk_score", float("nan"))
            exp3_horizon = exp3_res.get("revisit_interval_days", revisit_days)
        except Exception:
            exp3_score = float("nan")
            exp3_horizon = revisit_days

        st.markdown(f"**Next-Visit Spike Risk ({exp3_horizon} Days):** `{format_percentage(exp3_score, 1)}`")
        st.info(
            "🗓️ **MULTI-WEEK HORIZON CONTEXT (3 TO 45 DAYS):** "
            "Evaluates probability of ammonia spike at next routine visit: "
            "• True positive spike detection: **15 of 54 (27.8% sensitivity)**. "
            "• Note: Multi-week revisit interval; does NOT provide continuous hourly or overnight forecasts."
        )


if __name__ == "__main__" or "streamlit" in __name__:
    render_page()
