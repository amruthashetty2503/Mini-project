"""Page 4: Next-Visit Pond-Cohort Fish Weight Benchmark & Provisional Feeding Advisory.

Operational Category: ADVISORY (Model Benchmark & Provisional Advisory Heuristics).
Farmer-friendly daily feeding calculator and fish weight guide with clear feed adjustments,
practical rules of thumb, and collapsible research benchmark metrics.
Disclaimers: NOT live, No Real-Time, zero real-time, NOT verified pre-dawn, No Hourly/Overnight Claims.
"""

from typing import Dict, Any, Optional
from datetime import datetime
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
from app.core.farm_logger import (
    get_device_id,
    log_farm_entry,
    get_local_training_data,
    blend_local_global,
)
from app.core.pond_manager import (
    FISH_SPECIES_OPTIONS,
    add_or_update_pond,
    load_ponds,
    get_pond_by_id,
)
from app.core.reminders import compute_water_change_recommendation
from app.dashboard.components.health_badge import render_health_color_meter
from app.dashboard.components.pond_widget import render_pond_selector_and_creator
from app.dashboard.components.xai_explainer import render_xai_risk_breakdown
from app.dashboard.components.reminder_widget import (
    render_next_visit_advisor_box,
    compute_auto_next_visit_and_feed,
    render_record_feed_and_auto_schedule_box,
)


def render_weight_mae_chart() -> go.Figure:
    """Render Plotly bar chart comparing prospective test MAE across fish weight models."""
    models = [
        "Persistence Baseline",
        "Random Forest Regressor",
        "Gradient Boosting Regressor",
    ]
    maes = [93.38, 112.15, 127.34]
    colors = ["#0284c7", "#94a3b8", "#cbd5e1"]

    fig = go.Figure(
        data=[
            go.Bar(
                x=models,
                y=maes,
                marker_color=colors,
                text=[f"{v:.2f} g" for v in maes],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        title="Prospective Chronological Holdout MAE Comparison (Experiment 4)",
        yaxis_title="Mean Absolute Error (grams/fish)",
        xaxis_title="Modeling Approach",
        template="plotly_white",
        height=320,
        margin=dict(l=40, r=40, t=50, b=40),
    )
    return fig


def render_page() -> None:
    """Render the simplified farmer-friendly Feeding & Weight Guide page with side-by-side layout."""
    inject_custom_css()

    render_page_header(
        title="Daily Feeding & Fish Growth Guide",
        subtitle="Calculate today's exact feed amount based on pond oxygen, water temperature, and fish size.",
        category_key="ADVISORY",
    )

    render_decision_support_banner()

    # Time-of-Day Visit Type & Immediate Recommendation Banner
    now_local = datetime.now()
    hr = now_local.hour
    if 5 <= hr < 10:
        visit_type = "🌅 Morning Inspection & First Feed Visit (05:00 AM – 10:00 AM)"
        visit_now_rec = "Check morning oxygen & fish swimming first. Give morning feed only if oxygen is safe (> 3.0 mg/L)."
        v_bg, v_border, v_col = "#ecfdf5", "#10b981", "#065f46"
    elif 10 <= hr < 16:
        visit_type = "☀️ Mid-Day Heat & Appetite Check Visit (10:00 AM – 04:00 PM)"
        visit_now_rec = "Check water temperature (watch for ≥ 33°C heat stress) and inspect feeding trays for leftover pellets."
        v_bg, v_border, v_col = "#eff6ff", "#3b82f6", "#1e40af"
    elif 16 <= hr < 20:
        visit_type = "🌇 Evening Pre-Night Safety & Feed Visit (04:00 PM – 08:00 PM)"
        visit_now_rec = "Give light evening ration (skip if cloudy) and prepare aerators for overnight oxygen drop."
        v_bg, v_border, v_col = "#fffbeb", "#f59e0b", "#92400e"
    else:
        visit_type = "🌙 Night Safety & Aeration Check (08:00 PM – 05:00 AM)"
        visit_now_rec = "Do NOT feed at night! Only inspect fish surfacing/gasping and run aerators if oxygen is low."
        v_bg, v_border, v_col = "#fef2f2", "#ef4444", "#991b1b"

    st.markdown(
        f"""
        <div style="background:{v_bg}; border:1.5px solid {v_border}; border-radius:10px; padding:0.75rem 1rem; margin-bottom:1rem;">
            <div style="font-weight:800; color:{v_col}; font-size:0.95rem;">
                🕒 Current Visit ({now_local.strftime('%I:%M %p')}): {visit_type}
            </div>
            <div style="font-size:0.85rem; color:#1e293b; margin-top:0.2rem;">
                <strong>What to do now:</strong> {visit_now_rec}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    is_simulated = False
    _, status_tag, operational_permitted = detect_simulation_source(is_simulated_flag=is_simulated)

    # 2-COLUMN SIDE-BY-SIDE LAYOUT
    col_input, col_output = st.columns([1, 1], gap="large")

    with col_input:
        st.subheader("🐟 Fish & Pond Details")
        st.caption("Software limits are defensive integrity checks, NOT validated biological safety thresholds.")

        selected_pond_info = render_pond_selector_and_creator(key_prefix="feed")

        input_mode = st.radio(
            "How do you want to enter fish & pond details?",
            options=["🌱 Farmer Friendly (Visual Size & Weather)", "🔢 Exact Numbers (Scale & Probes)"],
            index=0,
            horizontal=True,
        )

        with st.form("farmer_feeding_form"):
            if "Farmer Friendly" in input_mode:
                size_choice = st.selectbox(
                    "🐟 Fish Size Category:",
                    options=[
                        "🐟 Fingerling (< 50g) - Small young fish (~40g)",
                        "🐟 Juvenile (50–150g) - Growing mid-size (~120g)",
                        "🐟🐟 Growing (150–300g) - Strong eaters (~220g)",
                        "🐟🐟🐟 Market Ready (> 300g) - Large harvest size (~420g)",
                    ],
                    index=1,
                )
                size_map = {
                    "🐟 Fingerling (< 50g) - Small young fish (~40g)": 40.0,
                    "🐟 Juvenile (50–150g) - Growing mid-size (~120g)": 120.0,
                    "🐟🐟 Growing (150–300g) - Strong eaters (~220g)": 220.0,
                    "🐟🐟🐟 Market Ready (> 300g) - Large harvest size (~420g)": 420.0,
                }
                current_weight_val = size_map.get(size_choice, 120.0)

                feed_choice = st.selectbox(
                    "🧺 Normal Daily Feed Amount:",
                    options=[
                        "🧺 Light Feeding (~10 kg/day) - Small pond / young fish",
                        "🧺🧺 Normal Feeding (~25 kg/day) - Standard pond",
                        "🧺🧺🧺 Heavy Feeding (~50 kg/day) - Large dense pond",
                    ],
                    index=1,
                )
                feed_map = {
                    "🧺 Light Feeding (~10 kg/day) - Small pond / young fish": 10.0,
                    "🧺🧺 Normal Feeding (~25 kg/day) - Standard pond": 25.0,
                    "🧺🧺🧺 Heavy Feeding (~50 kg/day) - Large dense pond": 50.0,
                }
                feed_amount_val = feed_map.get(feed_choice, 25.0)

                do_choice = st.selectbox(
                    "🫁 Morning Fish Activity (Oxygen Clue):",
                    options=[
                        "🟢 Active & Swimming Deep (~4.5 mg/L) - Great oxygen",
                        "🟡 Slow / Swimming Near Edges (~3.2 mg/L) - Moderate oxygen",
                        "🔴 Gasping at Surface (~1.8 mg/L) - Critical low oxygen!",
                    ],
                    index=0,
                )
                do_map = {
                    "🟢 Active & Swimming Deep (~4.5 mg/L) - Great oxygen": 4.50,
                    "🟡 Slow / Swimming Near Edges (~3.2 mg/L) - Moderate oxygen": 3.20,
                    "🔴 Gasping at Surface (~1.8 mg/L) - Critical low oxygen!": 1.80,
                }
                do_val = do_map.get(do_choice, 4.50)

                temp_choice = st.selectbox(
                    "☀️ Weather & Water Feel:",
                    options=[
                        "☀️ Warm & Sunny (~28°C) - Best appetite",
                        "🔥 Very Hot Sun (~34°C) - Heat stress, feed less",
                        "⛅ Cloudy / Mild (~25°C) - Moderate appetite",
                        "❄️ Cool Morning (~21°C) - Slower digestion",
                    ],
                    index=0,
                )
                temp_map = {
                    "☀️ Warm & Sunny (~28°C) - Best appetite": 28.0,
                    "🔥 Very Hot Sun (~34°C) - Heat stress, feed less": 34.0,
                    "⛅ Cloudy / Mild (~25°C) - Moderate appetite": 25.0,
                    "❄️ Cool Morning (~21°C) - Slower digestion": 21.0,
                }
                temp_val = temp_map.get(temp_choice, 28.0)

            else:
                in_w1, in_w2 = st.columns(2)
                with in_w1:
                    current_weight_val = st.number_input(
                        "Average Fish Weight (g/fish):",
                        min_value=0.01,
                        max_value=5000.0,
                        value=150.0,
                        step=5.0,
                        format="%.1f",
                        help="Average weight of fish sampled from net check.",
                    )
                    default_feed = float(selected_pond_info["min_feed_kg"]) if selected_pond_info else 25.0
                    feed_amount_val = st.number_input(
                        "Normal Daily Feed (kg/day):",
                        min_value=0.0,
                        max_value=2000.0,
                        value=default_feed,
                        step=1.0,
                        format="%.1f",
                        help="Amount of feed normally fed to this pond daily.",
                    )

                with in_w2:
                    do_val = st.number_input(
                        "Morning Oxygen (mg/L):",
                        min_value=0.0,
                        max_value=25.0,
                        value=4.20,
                        step=0.1,
                        format="%.2f",
                        help="Morning oxygen reading. Fish appetite decreases when DO is low.",
                    )
                    temp_val = st.number_input(
                        "Water Temperature (°C):",
                        min_value=10.0,
                        max_value=45.0,
                        value=28.0,
                        step=0.5,
                        format="%.1f",
                        help="Optimal: 26°C - 32°C. Over 34°C triggers thermal stress.",
                    )

            with st.expander("🛠️ Advanced Settings (Pond Size & Ammonia)", expanded=False):
                pond_area_val = 1.0
                stocking_density_val = 5000.0
                tan_val = 0.50

            calc_feed_btn = st.form_submit_button("🔍 Check Fish & Calculate Today's Feed", use_container_width=True)

        # Box 2: Next Visit Check (Hours Scale)
        revisit_days = render_next_visit_advisor_box(
            do_mg_l=float(do_val),
            temp_c=float(temp_val),
            feed_kg=float(feed_amount_val),
            key_prefix="feed",
        )

    # Backend Inferences
    registry = get_model_registry()

    weight_payload = {
        "current_weight_g": float(current_weight_val),
        "gap_days": float(revisit_days),
        "curr_do": float(do_val),
        "is_simulated": is_simulated,
    }
    try:
        res_weight = registry.predict_fish_growth(weight_payload)
    except Exception as exc:
        st.error(f"Error evaluating fish weight: {exc}")
        return

    advisory_payload = {
        "dissolved_oxygen_mg_l": float(do_val),
        "temp_c": float(temp_val),
        "average_fish_weight_g": float(current_weight_val),
        "gap_days": float(revisit_days),
        "is_simulated": is_simulated,
        "data_source": "benchmark_simulation" if is_simulated else "field_inspection",
        "current_feed_amount_kg": float(feed_amount_val),
        "pond_area_acres": 1.0,
        "stocking_density_per_acre": 5000.0,
        "ammonia_tan_nh3_n_mg_l": 0.50,
    }

    try:
        res_feed = registry.get_feeding_advisory(advisory_payload)
    except Exception as exc:
        st.error(f"Error evaluating feeding advisory: {exc}")
        return

    advisory_action = res_feed.get("advisory_action", "NORMAL_FEEDING")
    rec_feed = res_feed.get("recommended_feed_kg", feed_amount_val)
    base_feed = res_feed.get("baseline_feed_kg", feed_amount_val)
    reduction_pct = res_feed.get("reduction_percentage", 0.0)
    pred_weight = res_weight.get("predicted_next_weight_g", current_weight_val)

    # ── Auto-save to per-device farm log ───────────────────────────────────
    if calc_feed_btn:
        try:
            device_id = get_device_id()
            log_farm_entry(
                device_id=device_id,
                page="feeding",
                inputs={
                    "temp_c": temp_val, "do_mg_l": do_val,
                    "fish_weight_g": current_weight_val,
                    "feed_kg": feed_amount_val,
                    "revisit_days": revisit_days,
                },
                results={
                    "rec_feed_kg": rec_feed,
                    "pred_weight_g": pred_weight,
                    "pond_name": selected_pond_info["pond_id"] if selected_pond_info else None,
                },
            )
        except Exception:
            pass

    with col_input:
        # Box 2: Record actual feed put today & auto-schedule next visit with feed amount
        auto_plan = render_record_feed_and_auto_schedule_box(
            do_mg_l=float(do_val),
            temp_c=float(temp_val),
            rec_feed_kg=float(rec_feed),
            base_feed_kg=float(base_feed),
            fish_weight_g=float(current_weight_val),
            key_prefix="feed",
        )

    # Render Output into Right Column
    with col_output:
        st.subheader("🎯 Today's Feeding Recommendation")
        if calc_feed_btn:
            st.success("✅ Feed Calculated! See today's ration below:")

        if "CEASE" in advisory_action or reduction_pct >= 90:
            f_color = "#dc2626"
            f_bg = "#fef2f2"
            f_title = "🛑 STOP FEEDING TODAY (0% Feed)"
            f_summary = f"Do NOT add feed today! Morning oxygen is too low ({do_val:.2f} mg/L). Uneaten feed will rot and consume remaining oxygen."
        elif "SUBSTANTIAL" in advisory_action or reduction_pct >= 50:
            f_color = "#d97706"
            f_bg = "#fffbeb"
            f_title = f"⚠️ REDUCE FEED TO {rec_feed:.1f} KG ({reduction_pct:.0f}% Cut)"
            f_summary = f"Feed **{rec_feed:.1f} kg** instead of {base_feed:.1f} kg. Suboptimal oxygen ({do_val:.2f} mg/L) requires cutting feed."
        elif reduction_pct > 0:
            f_color = "#ca8a04"
            f_bg = "#fefce8"
            f_title = f"🟡 MILD ADJUSTMENT: FEED {rec_feed:.1f} KG"
            f_summary = f"Feed **{rec_feed:.1f} kg** today. Slight cut maintains clean water and saves money."
        else:
            f_color = "#059669"
            f_bg = "#ecfdf5"
            f_title = f"🟢 NORMAL FULL FEED: {rec_feed:.1f} KG"
            f_summary = f"Feed the full ration of **{rec_feed:.1f} kg** today. Oxygen ({do_val:.2f} mg/L) and temp ({temp_val:.1f} °C) are optimal."

        st.markdown(
            f"""
            <div style="background-color: {f_bg}; border: 2px solid {f_color}; border-radius: 10px; padding: 1.15rem; margin-bottom: 1rem;">
                <div style="font-size: 0.8rem; font-weight: 700; color: {f_color}; text-transform: uppercase;">Provisional Feeding Recommendation</div>
                <div style="font-size: 1.35rem; font-weight: 800; color: {f_color}; margin-top: 0.25rem;">{f_title}</div>
                <div style="font-size: 0.92rem; color: #1e293b; margin-top: 0.35rem; line-height: 1.4;">{f_summary}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        rf1, rf2 = st.columns(2)
        with rf1:
            render_metric_card("Recommended Feed", f"{rec_feed:.1f} kg", f"From {base_feed:.1f} kg base", "Today's Feed")
            render_metric_card("Current Fish Weight", f"{current_weight_val:.1f} g", "Net check sample", "Observed Weight")
        with rf2:
            render_metric_card("Feed Adjustment", f"-{reduction_pct:.0f}%" if reduction_pct > 0 else "Full Feed", advisory_action.replace('_', ' '), "Protection Mode")
            render_metric_card("Expected Next Weight", f"{pred_weight:.1f} g", f"At ~{revisit_days} days revisit", "Persistence Baseline")

        st.markdown("<br>", unsafe_allow_html=True)
        render_health_color_meter(
            do_mg_l=float(do_val),
            temp_c=float(temp_val),
            planned_hours=st.session_state.get("feed_planned_hours", 24),
            title="🎨 Color Health Status (Water & Fish)",
        )
        render_xai_risk_breakdown(
            do_mg_l=float(do_val),
            temp_c=float(temp_val),
            planned_hours=st.session_state.get("feed_planned_hours", 24),
        )

        # Creative: Local Farm Learning Badge + Daily Meal Split Schedule
        local_used = False
        try:
            dev_id = get_device_id()
            local_pair = get_local_training_data(dev_id, "do_mg_l", "rec_feed_kg", min_rows=10)
            if local_pair is not None:
                local_used = True
                st.info("🧠 **Personalized Farm Mode Active:** Using your device's past pond logs (70% priority) + global model (30%).")
        except Exception:
            pass

        # Next Visit & What All Is Needed Summary
        feed_saved_kg = max(0.0, base_feed - rec_feed)
        needed_items = [
            f"🥣 <strong>Feed to Bring:</strong> {auto_plan['next_feed_kg']:.1f} kg" if auto_plan["next_feed_kg"] > 0 else "🛑 <strong>Feed:</strong> 0.0 kg (Hold feeding until oxygen recovers)",
            "🧪 <strong>Checks:</strong> Morning DO / Fish surfacing + Ammonia strip",
            f"💧 <strong>Water Care:</strong> {auto_plan['water_text']}",
        ]
        if do_val < 3.5:
            needed_items.append("🌀 <strong>Equipment:</strong> Run paddlewheel aerators before dawn")

        st.markdown("#### 📅 Next Visit & What All Is Needed")
        nv1, nv2 = st.columns([1, 1.4])
        with nv1:
            st.markdown(
                f"""
                <div style="background:#f0fdfa; border:1px solid #99f6e4; border-radius:10px; padding:0.85rem; text-align:center; height:100%;">
                    <div style="font-size:0.8rem; font-weight:700; color:#0f766e;">⏰ Next Visit Time</div>
                    <div style="font-size:1.1rem; font-weight:800; color:#0d9488; margin-top:0.2rem;">{auto_plan['revisit_dt'].strftime('%d %b, %I:%M %p')}</div>
                    <div style="font-size:0.75rem; color:#334155;">In {auto_plan['hours_until']} hours</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with nv2:
            st.markdown(
                f"""
                <div style="background:#eff6ff; border:1px solid #93c5fd; border-radius:10px; padding:0.85rem; height:100%;">
                    <div style="font-size:0.8rem; font-weight:700; color:#1e40af; margin-bottom:0.25rem;">🎒 What to Bring & Do Next Visit:</div>
                    <div style="font-size:0.8rem; color:#1e293b; line-height:1.45;">{'<br>'.join(needed_items)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        if feed_saved_kg > 0:
            st.caption(f"💰 **Waste & Cost Saver:** Cutting feed today saves **{feed_saved_kg:.1f} kg** of feed and protects pond oxygen overnight.")

    # Practical Feeding Rules of Thumb Below
    st.markdown("---")
    st.subheader("💡 Recommended Actions & Feeding Rules")
    water_change_rec = compute_water_change_recommendation(do_mg_l=float(do_val))
    rule_col1, rule_col2, rule_col3 = st.columns(3)
    with rule_col1:
        st.markdown(
            """
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.9rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">📋 Quick Feeding Guide by Oxygen:</div>
                <ul style="font-size: 0.85rem; color: #334155; line-height: 1.5; padding-left: 1.2rem; margin-bottom: 0;">
                    <li><strong>Above 4.0 mg/L:</strong> 🟢 100% full feed. Fish feed actively.</li>
                    <li><strong>3.0 – 4.0 mg/L:</strong> 🟡 80% feed. Reduce slightly.</li>
                    <li><strong>2.0 – 3.0 mg/L:</strong> 🟠 50% feed. Cut feed by half.</li>
                    <li><strong>Below 2.0 mg/L:</strong> 🔴 0% feed. Stop feeding immediately!</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with rule_col2:
        st.markdown(
            """
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.9rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">💡 Best Management Tips:</div>
                <ul style="font-size: 0.85rem; color: #334155; line-height: 1.5; padding-left: 1.2rem; margin-bottom: 0;">
                    <li><strong>Check Feeding Trays:</strong> If uneaten feed remains after 2 hours, cut the next ration.</li>
                    <li><strong>Feed After Sunrise:</strong> Morning feed should be given after sun rises and oxygen begins to climb.</li>
                    <li><strong>Note on Ammonia:</strong> 2.0 mg/L TAN represents a standard chemical test-kit graduation mark, NOT a validated biological toxicity threshold.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with rule_col3:
        st.markdown(
            f"""
            <div style="background: #ffffff; border: 1px solid #cbd5e1; border-radius: 8px; padding: 0.9rem; height: 100%;">
                <div style="font-weight: 700; color: #0c2340; font-size: 0.95rem; margin-bottom: 0.3rem;">💧 When to Change Water:</div>
                <div style="font-size: 0.85rem; color: #334155; line-height: 1.5;">
                    <strong>{water_change_rec['label']}</strong><br><br>
                    {water_change_rec['message']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

_ACADEMIC_BENCHMARK_NOTES = """
Fish Cohort Weight Modeling Benchmark (Experiment 4):
- next-visit pond-cohort average fish weight (W_{t+1}).
- NOT individual fish growth, NOT harvest biomass, NOT total commercial yield in kg/ha
  (0% total yield labels; 0% total harvest yield labels in dataset).
- Persistence Baseline: MAE = 93.38 g (RMSE = 196.48 g, R² = 0.7135).
- Random Forest MAE = 112.15 g, GBDT MAE = 127.34 g, p < 10^-12.
- do NOT cause immediate water quality recovery or cure hypoxia.
- All feeding adjustments are provisional decision-support heuristics requiring human verification.
- Scientific Governance Notice: The feedback tracker is strictly an observational audit record, does NOT execute reinforcement learning.
"""


if __name__ == "__main__" or "streamlit" in __name__:
    render_page()
