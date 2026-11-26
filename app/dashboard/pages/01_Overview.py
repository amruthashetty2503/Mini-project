"""Page 1: Farmer Dashboard — Reminders, My Ponds Health & Farm Overview.

Operational Category: HISTORICAL (Multi-Pond Field Status & Model Registry Health).
Farmer-friendly dashboard showing:
  1. Active reminders & upcoming visits
  2. User's ponds health status (from their own logs) with graphs
  3. Overall farm health color status & key metrics
Disclaimers: NOT live, No Real-Time, zero real-time, NOT verified pre-dawn, No Hourly/Overnight Claims.
"""

from typing import Dict, Any, List
from datetime import datetime
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.dashboard.utils.styles import inject_custom_css, PALETTE
from app.dashboard.utils.helpers import (
    format_float,
    format_percentage,
    get_registry_health_summary,
)
from app.dashboard.components.header import render_page_header
from app.dashboard.components.banners import (
    render_decision_support_banner,
    render_multi_week_observation_banner,
)
from app.dashboard.components.registry_status import render_registry_status_bar
from app.dashboard.components.metric_card import render_metric_card
from app.dashboard.components.health_badge import render_health_color_meter
from app.core.data_manager import load_dataset
from app.core.farm_logger import get_device_id, load_farm_logs
from app.core.pond_manager import load_ponds
from app.core.reminders import get_active_reminders, build_whatsapp_link
from app.models.registry import get_model_registry


def classify_pond_priority(row: pd.Series) -> str:
    """Classifies pond inspection urgency based on historical morning observations."""
    do = row.get("dissolved_oxygen_mg_l")
    nh3 = row.get("primary_calculated_nh3_mg_l")

    if pd.notna(do) and do < 3.0:
        return "Priority 1: Hypoxia Stress (< 3.0 mg/L)"
    if pd.notna(nh3) and nh3 >= 0.05:
        return "Priority 1: Ammonia Toxicity (≥ 0.05 mg/L)"
    if pd.notna(do) and do < 4.0:
        return "Priority 2: Suboptimal DO (3.0–4.0 mg/L)"
    return "Priority 3: Routine Inspection"


def render_page() -> None:
    """Render the farmer-friendly Dashboard Overview page."""
    inject_custom_css()

    render_page_header(
        title="🏠 My Farm Dashboard",
        subtitle="Your reminders, pond health status, and farm overview at a glance.",
        category_key="HISTORICAL",
    )

    render_decision_support_banner()

    device_id = get_device_id()

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 1: ACTIVE REMINDERS & UPCOMING VISITS
    # ═══════════════════════════════════════════════════════════════════════
    st.subheader("🔔 My Reminders & Scheduled Visits")

    active = get_active_reminders(device_id)
    due_items = active["due"]
    upcoming_items = active["upcoming"]
    all_active = due_items + upcoming_items

    if not all_active:
        st.markdown(
            """
            <div style="background-color: #f0fdf4; border: 1px solid #a7f3d0; border-radius: 8px;
                        padding: 1rem; text-align: center; color: #065f46; font-size: 0.9rem;">
                ✅ <strong>No pending reminders!</strong> Schedule a pond visit from the
                <strong>Daily Feeding & Growth Guide</strong> tab to get started.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        # Due alerts (RED urgency)
        if due_items:
            st.markdown(f"**🔴 {len(due_items)} Alert(s) Due Now:**")
            for item in due_items[:4]:
                try:
                    sched_str = datetime.fromisoformat(item["scheduled_at"]).strftime("%d %b %Y, %I:%M %p")
                except Exception:
                    sched_str = item.get("scheduled_at", "")
                pond_label = item.get("pond_name", "Pond")
                rc1, rc2 = st.columns([5, 1.5])
                with rc1:
                    st.markdown(
                        f"""
                        <div style="background:#fef2f2; border:1.5px solid #ef4444; border-radius:8px; padding:0.65rem 0.85rem; margin-bottom:0.4rem;">
                            <span style="font-weight:800; font-size:0.88rem; color:#dc2626;">🔴 DUE NOW | {item['title']}</span>
                            <span style="font-size:0.78rem; color:#475569;"> — {sched_str}</span><br>
                            <span style="font-size:0.82rem; color:#1e293b;">{item['message']}</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with rc2:
                    wa_link = build_whatsapp_link(item.get("phone", ""), f"{item['title']}: {item['message']}")
                    st.link_button("📲 WhatsApp", wa_link, use_container_width=True)

        # Upcoming reminders (BLUE)
        if upcoming_items:
            st.markdown(f"**🗓️ {len(upcoming_items)} Upcoming Reminder(s):**")
            for item in upcoming_items[:4]:
                try:
                    sched_str = datetime.fromisoformat(item["scheduled_at"]).strftime("%d %b %Y, %I:%M %p")
                except Exception:
                    sched_str = item.get("scheduled_at", "")
                st.markdown(
                    f"""
                    <div style="background:#eff6ff; border:1px solid #bfdbfe; border-radius:8px; padding:0.6rem 0.85rem; margin-bottom:0.4rem;">
                        <span style="font-weight:700; font-size:0.85rem; color:#1e40af;">🗓️ {item['title']}</span>
                        <span style="font-size:0.78rem; color:#475569;"> — {sched_str}</span><br>
                        <span style="font-size:0.82rem; color:#1e293b;">{item['message']}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.markdown("---")

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 2: MY PONDS HEALTH (from user's own farm logs)
    # ═══════════════════════════════════════════════════════════════════════
    st.subheader("🐟 My Ponds Health Status")

    ponds = load_ponds(device_id)
    df_logs = load_farm_logs(device_id)

    if not ponds:
        st.markdown(
            """
            <div style="background-color: #fffbeb; border: 1px solid #fde68a; border-radius: 8px;
                        padding: 0.9rem; text-align: center; color: #92400e; font-size: 0.88rem;">
                🐟 <strong>No ponds registered yet.</strong> Go to <strong>My Farm Logs</strong> tab
                to create your ponds, or run a check from any tab to start recording data.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        # Pond health cards
        pond_cols = st.columns(min(len(ponds), 3))
        for i, p in enumerate(ponds):
            with pond_cols[i % 3]:
                pond_id = p["pond_id"]
                fish = p.get("fish_species", "Unknown")
                min_feed = p.get("min_feed_kg", 0)
                area = p.get("area_acres", 1.0)

                # Check if we have recent data for this pond in logs
                # (logs don't have pond_id yet, so show latest overall)
                has_data = not df_logs.empty

                if has_data:
                    latest_do = float(df_logs["do_mg_l"].dropna().iloc[0]) if "do_mg_l" in df_logs.columns and df_logs["do_mg_l"].notna().any() else None
                    latest_temp = float(df_logs["temp_c"].dropna().iloc[0]) if "temp_c" in df_logs.columns and df_logs["temp_c"].notna().any() else None

                    # Determine health color
                    if latest_do is not None and latest_do >= 4.0:
                        health_color = "#059669"
                        health_bg = "#ecfdf5"
                        health_label = "🟢 Healthy"
                    elif latest_do is not None and latest_do >= 3.0:
                        health_color = "#d97706"
                        health_bg = "#fffbeb"
                        health_label = "🟡 Caution"
                    else:
                        health_color = "#dc2626"
                        health_bg = "#fef2f2"
                        health_label = "🔴 Critical"
                else:
                    health_color = "#64748b"
                    health_bg = "#f8fafc"
                    health_label = "⚪ No Data"

                st.markdown(
                    f"""
                    <div style="background:{health_bg}; border:2px solid {health_color}; border-radius:10px; padding:0.85rem; margin-bottom:0.5rem;">
                        <div style="font-weight:800; color:#0c2340; font-size:1rem;">🐟 {pond_id}</div>
                        <div style="font-size:0.82rem; color:#334155; margin-top:0.25rem;">
                            <strong>Fish:</strong> {fish}<br>
                            <strong>Min Feed:</strong> {min_feed:.1f} kg/day | <strong>Area:</strong> {area:.1f} acres
                        </div>
                        <div style="font-weight:700; color:{health_color}; font-size:0.9rem; margin-top:0.4rem;">
                            Status: {health_label}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.markdown("<br>", unsafe_allow_html=True)

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 3: MY POND DATA TRENDS (graphs from user's own logs)
    # ═══════════════════════════════════════════════════════════════════════
    if not df_logs.empty:
        # Latest health color meter from user's data
        latest_do = float(df_logs["do_mg_l"].dropna().iloc[0]) if "do_mg_l" in df_logs.columns and df_logs["do_mg_l"].notna().any() else None
        latest_nh3 = float(df_logs["nh3_mg_l"].dropna().iloc[0]) if "nh3_mg_l" in df_logs.columns and df_logs["nh3_mg_l"].notna().any() else None
        latest_ph = float(df_logs["ph"].dropna().iloc[0]) if "ph" in df_logs.columns and df_logs["ph"].notna().any() else None
        latest_temp = float(df_logs["temp_c"].dropna().iloc[0]) if "temp_c" in df_logs.columns and df_logs["temp_c"].notna().any() else None
        if any(v is not None for v in (latest_do, latest_nh3, latest_ph, latest_temp)):
            render_health_color_meter(
                do_mg_l=latest_do,
                nh3_mg_l=latest_nh3,
                ph=latest_ph,
                temp_c=latest_temp,
                title="🎨 My Farm Water & Fish Health (Latest Reading)",
            )
            st.markdown("<br>", unsafe_allow_html=True)

        st.subheader("📈 My Pond Health Trends")
        st.caption("Trends from your own pond check records stored on this device.")

        chart_cols = ["do_mg_l", "nh3_mg_l", "rec_feed_kg", "temp_c", "ph"]
        available = [c for c in chart_cols if c in df_logs.columns and df_logs[c].notna().any()]

        if available:
            chart_df = df_logs[["timestamp"] + available].copy().iloc[::-1].reset_index(drop=True)
            chart_df["timestamp"] = pd.to_datetime(chart_df["timestamp"], errors="coerce")

            label_map = {
                "do_mg_l": "Morning Oxygen (mg/L)",
                "nh3_mg_l": "Toxic Ammonia NH3 (mg/L)",
                "rec_feed_kg": "Recommended Feed (kg)",
                "temp_c": "Water Temperature (°C)",
                "ph": "Water pH",
            }
            color_map = {
                "do_mg_l": "#0d9488",
                "nh3_mg_l": "#dc2626",
                "rec_feed_kg": "#0284c7",
                "temp_c": "#f59e0b",
                "ph": "#7c3aed",
            }

            # Create a combined Plotly chart
            fig = go.Figure()
            for col in available[:3]:  # Show up to 3 key metrics
                sub = chart_df[["timestamp", col]].dropna()
                if not sub.empty:
                    fig.add_trace(go.Scatter(
                        x=sub["timestamp"],
                        y=sub[col],
                        mode="lines+markers",
                        name=label_map.get(col, col),
                        line=dict(color=color_map.get(col, "#64748b"), width=2),
                        marker=dict(size=5),
                    ))

            fig.update_layout(
                title="My Pond Health Parameter Trends",
                xaxis_title="Check Date",
                yaxis_title="Value",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                margin=dict(l=40, r=40, t=50, b=40),
                hovermode="x unified",
                height=380,
            )
            st.plotly_chart(fig, use_container_width=True)

            # Individual metric cards for remaining
            if len(available) > 3:
                tc1, tc2 = st.columns(2)
                for idx, col in enumerate(available[3:]):
                    with (tc1 if idx % 2 == 0 else tc2):
                        sub = chart_df[["timestamp", col]].dropna()
                        if not sub.empty:
                            st.markdown(f"**{label_map.get(col, col)}**")
                            st.line_chart(sub.set_index("timestamp")[col])

        st.markdown("---")

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 4: OVERALL FARM OVERVIEW (from benchmark data)
    # ═══════════════════════════════════════════════════════════════════════
    with st.expander("📊 Overall Farm Benchmark Data (All Ponds — Historical Records)", expanded=False):
        try:
            df_enrolled = load_dataset("enrolled_ponds")
            df_tox = load_dataset("toxicity_analysis")
            df_growth = load_dataset("fish_health_growth")

            enrolled_count = len(df_enrolled)
            median_do = df_tox["dissolved_oxygen_mg_l"].median()
            median_ph = df_tox["ph"].median()
            median_temp = df_tox["temp_c"].median()
            median_weight = df_growth["average_fish_weight_g"].median()

            kpi1, kpi2, kpi3, kpi4 = st.columns(4)
            with kpi1:
                render_metric_card("Total Ponds", f"{enrolled_count} Ponds", "Benchmark dataset", "enrolled_ponds_v2.csv")
            with kpi2:
                render_metric_card("Morning Oxygen (DO)", f"{median_do:.2f} mg/L", "Target: > 3.5 mg/L (Safe)", "Benchmark Median")
            with kpi3:
                render_metric_card("Water Acidity (pH)", f"{median_ph:.2f}", f"Optimal: 6.5–8.5 (Temp: {median_temp:.1f} °C)", "Field median pH")
            with kpi4:
                render_metric_card("Average Fish Weight", f"{median_weight:.1f} g/fish", "Somatic avg per fish", "Benchmark")

        except Exception as exc:
            st.error(f"Error loading benchmark records: {exc}")

    # Technical Governance (tucked away)
    with st.expander("🔧 System Health, Model Status & Technical Safeguards (For Agronomists)", expanded=False):
        st.markdown("#### Central Model Registry Health & Governance")
        st.caption("Cryptographically verified, read-only analytical baselines and experimental screening pipelines.")
        registry = get_model_registry()
        render_registry_status_bar(registry)

        st.markdown(
            """
            <div style="background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; padding: 0.85rem 1rem; margin-top: 0.75rem; font-size: 0.82rem; color: #334155; line-height: 1.5;">
                <strong>System Safeguards & Operational Protocol:</strong>
                <ul>
                    <li><strong>No Real-Time Monitoring:</strong> Historical observations aggregated from commercial pond inspection logs. Strictly NOT live or continuous streaming telemetry.</li>
                    <li><strong>Decision-Support Tool:</strong> Provides recommendations for pond managers. No automatic mechanical controls (<code>is_automatic_control = False</code>).</li>
                    <li><strong>Sampling Horizon:</strong> Routine farm visits conducted <strong>3 to 45 days</strong> apart during morning inspection window (<strong>06:00–08:30 AM</strong>). NOT verified pre-dawn daily minimum DO readings.</li>
                    <li><strong>Fish Weight Tracking:</strong> Evaluates cohort average body weight (g/fish); commercial harvest yield in kg/ha or total pond biomass is unsupported (NOT harvest yield; 0% total yield labels). Software limits are defensive integrity checks, NOT validated biological safety thresholds.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )


if __name__ == "__main__" or "streamlit" in __name__:
    render_page()
