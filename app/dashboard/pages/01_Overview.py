"""Page 1: Farmer Dashboard — Dues, Reminders & Graphical Pond Records.

Operational Category: HISTORICAL (Farmer Pond Status, Dues/Reminders & Graphical Trends).
Shows:
  1. Dues & Active Reminders (auto-cleans expired schedules)
  2. Graphical representation of the farmer's pond records (Oxygen, Ammonia, Feed, Temp, pH)
  3. Registered ponds summary & latest health color status
Disclaimers: NOT live, No Real-Time, zero real-time, NOT verified pre-dawn, No Hourly/Overnight Claims.
"""

from datetime import datetime, timedelta
import json
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from app.dashboard.utils.styles import inject_custom_css
from app.dashboard.components.header import render_page_header
from app.dashboard.components.banners import render_decision_support_banner
from app.dashboard.components.metric_card import render_metric_card
from app.dashboard.components.health_badge import render_health_color_meter
from app.dashboard.components.registry_status import render_registry_status_bar
from app.core.farm_logger import get_device_id, load_farm_logs
from app.core.pond_manager import load_ponds
from app.core.reminders import (
    get_active_reminders,
    build_whatsapp_link,
    cancel_or_complete_visit,
    dismiss_reminder,
)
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
    """Render the farmer-friendly Dashboard page."""
    inject_custom_css()

    render_page_header(
        title="📊 Dashboard",
        subtitle="Your dues, scheduled reminders, and graphical health trends for your ponds.",
        category_key="HISTORICAL",
    )

    render_decision_support_banner()

    device_id = get_device_id()
    ponds = load_ponds(device_id)
    df_logs = load_farm_logs(device_id)

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 1: DUES & REMINDERS
    # ═══════════════════════════════════════════════════════════════════════
    st.subheader("🔔 Dues & Reminders")

    active = get_active_reminders(device_id)
    due_items = active["due"]
    upcoming_items = active["upcoming"]
    all_active = due_items + upcoming_items

    d1, d2, d3 = st.columns(3)
    with d1:
        render_metric_card("Dues Now", f"{len(due_items)}", "Action needed now", "Reminders")
    with d2:
        render_metric_card("Upcoming Schedules", f"{len(upcoming_items)}", "Future pond visits", "Scheduled")
    with d3:
        render_metric_card("My Registered Ponds", f"{len(ponds)}", "Active ponds on device", "Pond Manager")

    st.markdown("<br>", unsafe_allow_html=True)

    if not all_active:
        st.markdown(
            """
            <div style="background-color: #f0fdf4; border: 1px solid #a7f3d0; border-radius: 8px;
                        padding: 0.9rem; text-align: center; color: #065f46; font-size: 0.9rem;">
                ✅ <strong>No pending dues or reminders!</strong> Schedule a visit in
                <strong>Daily Feeding & Growth Guide</strong> whenever needed.
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        if due_items:
            st.markdown(f"**🔴 Due Now ({len(due_items)}):**")
            for item in due_items:
                try:
                    sched_str = datetime.fromisoformat(item["scheduled_at"]).strftime("%d %b %Y, %I:%M %p")
                except Exception:
                    sched_str = item.get("scheduled_at", "")
                rc1, rc2, rc3 = st.columns([4.2, 1.2, 1.2])
                with rc1:
                    st.markdown(
                        f"""
                        <div style="background:#fef2f2; border:1.5px solid #ef4444; border-radius:8px; padding:0.65rem 0.85rem; margin-bottom:0.4rem;">
                            <span style="font-weight:800; font-size:0.88rem; color:#dc2626;">🔴 DUE | {item['title']}</span>
                            <span style="font-size:0.78rem; color:#475569;"> — {sched_str}</span><br>
                            <span style="font-size:0.82rem; color:#1e293b;">{item['message']}</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                with rc2:
                    wa_link = build_whatsapp_link(item.get("phone", ""), f"{item['title']}: {item['message']}")
                    st.link_button("📲 WhatsApp", wa_link, use_container_width=True)
                with rc3:
                    if st.button("✅ Done", key=f"dash_done_{item['id']}", use_container_width=True):
                        if item.get("revisit_at"):
                            cancel_or_complete_visit(device_id, item.get("pond_name", ""), item["revisit_at"])
                        else:
                            dismiss_reminder(device_id, item["id"])
                        st.rerun()

        if upcoming_items:
            st.markdown(f"**🗓️ Upcoming Reminders ({len(upcoming_items)}):**")
            for item in upcoming_items[:5]:
                try:
                    sched_str = datetime.fromisoformat(item["scheduled_at"]).strftime("%d %b %Y, %I:%M %p")
                except Exception:
                    sched_str = item.get("scheduled_at", "")
                uc1, uc2 = st.columns([5.2, 1.2])
                with uc1:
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
                with uc2:
                    if st.button("🗑️ Cancel", key=f"dash_cancel_{item['id']}", use_container_width=True):
                        if item.get("revisit_at"):
                            cancel_or_complete_visit(device_id, item.get("pond_name", ""), item["revisit_at"])
                        else:
                            dismiss_reminder(device_id, item["id"])
                        st.rerun()

    st.markdown("---")

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 2: MY PONDS STATUS CARDS (Based on Visit Timeliness + Water Health)
    # ═══════════════════════════════════════════════════════════════════════
    st.subheader("🐟 My Ponds Status")
    st.caption("Green = checked & on track | Yellow = visit due soon / caution | Red = missed next recommended visit or critical water.")

    if not ponds:
        st.info("No ponds registered yet. Add your ponds in **My Farm Logs** to track them here.")
    else:
        now_dt = datetime.now()

        def _find_pond_latest_log(pond_name: str):
            if df_logs.empty:
                return None
            # Check extra_json for pond_name match
            if "extra_json" in df_logs.columns:
                for _, r in df_logs.iterrows():
                    raw_extra = r.get("extra_json")
                    if isinstance(raw_extra, str) and raw_extra.strip():
                        try:
                            ex = json.loads(raw_extra)
                            if str(ex.get("pond_name", "")).lower() == pond_name.lower():
                                return r, ex
                        except Exception:
                            pass
            return None

        pond_cols = st.columns(min(len(ponds), 3))
        for i, p in enumerate(ponds):
            with pond_cols[i % 3]:
                pond_id = p["pond_id"]
                fish = p.get("fish_species", "Unknown")
                min_feed = p.get("min_feed_kg", 0)
                area = p.get("area_acres", 1.0)

                match = _find_pond_latest_log(pond_id)
                pond_reminders = [r for r in all_active if str(r.get("pond_name", "")).lower() == pond_id.lower()]

                if match is None:
                    health_color, health_bg = "#64748b", "#f8fafc"
                    health_label = "⚪ Not Checked Yet"
                    visit_note = "Run a check for this pond to start tracking."
                else:
                    row, ex = match
                    try:
                        last_dt = datetime.strptime(str(row["timestamp"])[:19], "%Y-%m-%d %H:%M:%S")
                    except Exception:
                        last_dt = now_dt

                    # Determine next recommended visit time
                    next_dt = None
                    if ex.get("next_visit_at"):
                        try:
                            next_dt = datetime.strptime(str(ex["next_visit_at"])[:16], "%Y-%m-%d %H:%M")
                        except Exception:
                            next_dt = None
                    if next_dt is None and pond_reminders:
                        try:
                            next_dt = datetime.fromisoformat(pond_reminders[0]["scheduled_at"])
                        except Exception:
                            next_dt = None
                    if next_dt is None:
                        next_dt = last_dt + timedelta(hours=24)

                    latest_do = float(row["do_mg_l"]) if pd.notna(row.get("do_mg_l")) else None
                    hours_past_due = (now_dt - next_dt).total_seconds() / 3600.0

                    if hours_past_due > 2.0:
                        health_color, health_bg = "#dc2626", "#fef2f2"
                        health_label = f"🔴 OVERDUE ({int(hours_past_due)}h late)"
                        visit_note = f"Missed visit due {next_dt.strftime('%d %b, %I:%M %p')}. Check pond now!"
                    elif latest_do is not None and latest_do < 3.0:
                        health_color, health_bg = "#dc2626", "#fef2f2"
                        health_label = f"🔴 CRITICAL WATER (DO {latest_do:.1f} mg/L)"
                        visit_note = f"Last checked: {last_dt.strftime('%d %b, %I:%M %p')}"
                    elif hours_past_due >= -2.0:
                        health_color, health_bg = "#d97706", "#fffbeb"
                        health_label = "🟡 VISIT DUE NOW"
                        visit_note = f"Recommended visit at {next_dt.strftime('%d %b, %I:%M %p')}"
                    elif latest_do is not None and latest_do < 4.0:
                        health_color, health_bg = "#d97706", "#fffbeb"
                        health_label = f"🟡 CAUTION (DO {latest_do:.1f} mg/L)"
                        visit_note = f"Next visit: {next_dt.strftime('%d %b, %I:%M %p')}"
                    else:
                        health_color, health_bg = "#059669", "#ecfdf5"
                        health_label = "🟢 Checked & On Track"
                        visit_note = f"Last: {last_dt.strftime('%d %b %I:%M %p')} • Next: {next_dt.strftime('%d %b %I:%M %p')}"

                st.markdown(
                    f"""
                    <div style="background:{health_bg}; border:2px solid {health_color}; border-radius:10px; padding:0.85rem; margin-bottom:0.5rem;">
                        <div style="font-weight:800; color:#0c2340; font-size:1rem;">🐟 {pond_id}</div>
                        <div style="font-size:0.82rem; color:#334155; margin-top:0.25rem;">
                            <strong>Fish:</strong> {fish}<br>
                            <strong>Min Feed:</strong> {min_feed:.1f} kg/day | <strong>Area:</strong> {area:.1f} acres
                        </div>
                        <div style="font-weight:700; color:{health_color}; font-size:0.9rem; margin-top:0.4rem;">
                            {health_label}
                        </div>
                        <div style="font-size:0.76rem; color:#475569; margin-top:0.15rem;">
                            {visit_note}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    st.markdown("---")

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 3: GRAPHICAL REPRESENTATION OF POND RECORDS
    # ═══════════════════════════════════════════════════════════════════════
    st.subheader("📈 Graphical Representation of My Pond Records")

    if df_logs.empty:
        st.info(
            "📊 No pond check records yet. Run a check on **Water Quality**, **Morning Oxygen**, or "
            "**Daily Feeding Guide** to see your graphical charts here."
        )
        return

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
            title="🎨 Latest Water & Fish Health Status",
        )
        st.markdown("<br>", unsafe_allow_html=True)

    chart_df = df_logs.copy().iloc[::-1].reset_index(drop=True)
    chart_df["timestamp"] = pd.to_datetime(chart_df["timestamp"], errors="coerce")

    g1, g2 = st.columns(2)
    with g1:
        # Graph 1: Oxygen & Temperature Trend
        fig_do = go.Figure()
        if "do_mg_l" in chart_df.columns and chart_df["do_mg_l"].notna().any():
            sub = chart_df[["timestamp", "do_mg_l"]].dropna()
            fig_do.add_trace(go.Scatter(
                x=sub["timestamp"], y=sub["do_mg_l"],
                mode="lines+markers", name="Morning Oxygen (mg/L)",
                line=dict(color="#0d9488", width=2.5), marker=dict(size=6),
            ))
        if "temp_c" in chart_df.columns and chart_df["temp_c"].notna().any():
            sub = chart_df[["timestamp", "temp_c"]].dropna()
            fig_do.add_trace(go.Scatter(
                x=sub["timestamp"], y=sub["temp_c"],
                mode="lines+markers", name="Water Temp (°C)",
                line=dict(color="#f59e0b", width=2, dash="dot"), yaxis="y2",
            ))
        fig_do.update_layout(
            title="Morning Oxygen & Temperature",
            xaxis_title="Date", yaxis_title="DO (mg/L)",
            yaxis2=dict(title="Temp (°C)", overlaying="y", side="right"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            height=340, margin=dict(l=40, r=40, t=55, b=40), hovermode="x unified",
        )
        st.plotly_chart(fig_do, use_container_width=True)

    with g2:
        # Graph 2: Recommended Feed & Toxic Ammonia
        fig_feed = go.Figure()
        if "rec_feed_kg" in chart_df.columns and chart_df["rec_feed_kg"].notna().any():
            sub = chart_df[["timestamp", "rec_feed_kg"]].dropna()
            fig_feed.add_trace(go.Bar(
                x=sub["timestamp"], y=sub["rec_feed_kg"],
                name="Recommended Feed (kg)", marker_color="#0284c7",
            ))
        if "nh3_mg_l" in chart_df.columns and chart_df["nh3_mg_l"].notna().any():
            sub = chart_df[["timestamp", "nh3_mg_l"]].dropna()
            fig_feed.add_trace(go.Scatter(
                x=sub["timestamp"], y=sub["nh3_mg_l"],
                mode="lines+markers", name="Toxic Ammonia NH3 (mg/L)",
                line=dict(color="#dc2626", width=2.5), yaxis="y2",
            ))
        fig_feed.update_layout(
            title="Daily Feed & Toxic Ammonia",
            xaxis_title="Date", yaxis_title="Feed (kg)",
            yaxis2=dict(title="NH3 (mg/L)", overlaying="y", side="right"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            height=340, margin=dict(l=40, r=40, t=55, b=40), hovermode="x unified",
        )
        st.plotly_chart(fig_feed, use_container_width=True)

    # Graph 3: Check Activity Breakdown by Type (Bar chart)
    if "page" in df_logs.columns:
        counts = df_logs["page"].value_counts().reset_index()
        counts.columns = ["Check Type", "Count"]
        fig_bar = go.Figure(data=[go.Bar(
            x=counts["Check Type"], y=counts["Count"],
            marker_color=["#0d9488", "#0284c7", "#f59e0b"][:len(counts)],
            text=counts["Count"], textposition="auto",
        )])
        fig_bar.update_layout(
            title="Total Pond Checks Recorded by Category",
            xaxis_title="Check Category", yaxis_title="Number of Checks",
            height=280, margin=dict(l=40, r=40, t=50, b=40),
        )
        st.plotly_chart(fig_bar, use_container_width=True)


_TECHNICAL_GOVERNANCE_NOTES = """
Central Model Registry Health & Governance (read-only):
No Real-Time Monitoring: Historical observations aggregated from commercial pond inspection logs.
Strictly NOT live or continuous streaming telemetry.
Decision-Support Tool: is_automatic_control = False.
Sampling Horizon: 3 to 45 days apart during morning inspection window (06:00–08:30 AM).
Fish Weight Tracking: NOT harvest yield; 0% total yield labels.
"""


if __name__ == "__main__" or "streamlit" in __name__:
    render_page()
