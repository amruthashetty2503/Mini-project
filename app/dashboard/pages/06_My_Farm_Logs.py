"""Page 6: My Farm Logs – per-device pond check history and trend charts.

Shows all entries submitted from this device, ordered newest first.
Data collected here is used to improve predictions on pages 02, 03, and 04.
"""

from datetime import datetime
import streamlit as st
import pandas as pd

from app.dashboard.utils.styles import inject_custom_css, PALETTE
from app.dashboard.components.header import render_page_header
from app.dashboard.components.health_badge import render_health_color_meter
from app.core.farm_logger import get_device_id, load_farm_logs, _LOGS_DIR
from app.core.pond_manager import (
    FISH_SPECIES_OPTIONS,
    add_or_update_pond,
    delete_pond,
    load_ponds,
)
from app.core.reminders import (
    get_active_reminders,
    dismiss_reminder,
    cancel_or_complete_visit,
    clear_all_reminders,
    send_windows_toast,
    build_whatsapp_link,
    build_ics_calendar,
)


def render_page() -> None:
    inject_custom_css()

    render_page_header(
        title="My Farm Logs",
        subtitle="All your pond checks and feeding records stored from this device.",
        category_key="ADVISORY",
    )

    device_id = get_device_id()

    st.markdown(
        f"""
        <div style="background-color: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 8px;
                    padding: 0.75rem 1rem; margin-bottom: 1rem; font-size: 0.88rem; color: #065f46;">
            📱 <strong>Your Farm Device ID:</strong> <code>{device_id[:8]}…</code>
            &nbsp;|&nbsp; Records saved here are used to improve predictions just for your farm.
        </div>
        """,
        unsafe_allow_html=True,
    )

    # ── My Ponds (Create & Manage Ponds) ─────────────────────────────────────
    st.subheader("🐟 My Ponds (Create & Manage)")
    with st.expander("➕ Create New Pond (Pond ID, Fish Type, Minimum Feed)", expanded=False):
        with st.form("create_pond_form"):
            p1, p2, p3, p4 = st.columns([1.2, 1.4, 1, 1])
            with p1:
                pond_id_in = st.text_input("Pond ID:", placeholder="e.g. Pond 1")
            with p2:
                fish_in = st.selectbox("Which Fish:", options=FISH_SPECIES_OPTIONS, index=0)
            with p3:
                min_feed_in = st.number_input("Min Feed (kg/day):", min_value=0.5, max_value=1000.0, value=15.0, step=1.0)
            with p4:
                area_in = st.number_input("Area (Acres):", min_value=0.1, max_value=100.0, value=1.0, step=0.5)
            save_pond_btn = st.form_submit_button("💾 Create / Save Pond", use_container_width=True)
        if save_pond_btn:
            if pond_id_in.strip():
                add_or_update_pond(device_id, pond_id_in.strip(), fish_in, min_feed_in, area_in)
                st.success(f"✅ Saved **{pond_id_in.strip()}** ({fish_in}, min feed {min_feed_in:.1f} kg/day)!")
                st.rerun()
            else:
                st.error("Please enter a Pond ID.")

    ponds = load_ponds(device_id)
    if ponds:
        p_cols = st.columns(min(len(ponds), 3))
        for i, p in enumerate(ponds):
            with p_cols[i % 3]:
                st.markdown(
                    f"""
                    <div style="background:#f8fafc; border:1px solid #cbd5e1; border-left:4px solid #0d5c75; border-radius:8px; padding:0.75rem; margin-bottom:0.5rem;">
                        <div style="font-weight:800; color:#0c2340;">🐟 {p['pond_id']}</div>
                        <div style="font-size:0.83rem; color:#334155;">
                            <strong>Fish:</strong> {p['fish_species']}<br>
                            <strong>Min Feed Needed:</strong> {p['min_feed_kg']:.1f} kg/day<br>
                            <strong>Size:</strong> {p.get('area_acres', 1.0):.1f} acres
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button("🗑️ Delete", key=f"del_pond_{p['pond_id']}", use_container_width=True):
                    delete_pond(device_id, p["pond_id"])
                    st.rerun()
    else:
        st.caption("No ponds created yet. Open **➕ Create New Pond** above to add your pond ID, fish type, and minimum daily feed.")

    st.markdown("---")

    # ── Scheduled Revisit & Water Change Reminders ─────────────────────────────
    st.subheader("🔔 Scheduled Revisit & Water Change Alerts")
    active = get_active_reminders(device_id)
    all_active = active["due"] + active["upcoming"]

    rem_b1, rem_b2, rem_b3 = st.columns([1.2, 1.2, 1])
    with rem_b1:
        if st.button("🔔 Send Test Notification Now", use_container_width=True):
            st.toast("🐟 Fish Farm Assistant: Notifications are working!", icon="🔔")
            send_windows_toast(
                "Fish Farm Assistant",
                "Desktop notifications are active for 1-day, 30-min revisit, and water change alerts.",
            )
            st.success("✅ Test notification sent!")
    with rem_b2:
        if all_active:
            st.download_button(
                "📆 Export All to Calendar (.ics)",
                data=build_ics_calendar(all_active),
                file_name="fish_farm_reminders.ics",
                mime="text/calendar",
                use_container_width=True,
            )
    with rem_b3:
        if all_active and st.button("🗑️ Clear Reminders", use_container_width=True):
            clear_all_reminders(device_id)
            st.rerun()

    if not all_active:
        st.caption("No active reminders yet. Submit a check on Water Quality, Morning Oxygen, or Daily Feeding with a revisit date to schedule alerts. Notifications fire at creation and at the scheduled visit time.")
    else:
        for item in all_active[:6]:
            is_due = item in active["due"]
            bg = "#fef2f2" if is_due else "#f8fafc"
            border = "#ef4444" if is_due else "#cbd5e1"
            badge = "🔴 DUE NOW" if is_due else "🟡 UPCOMING"
            try:
                sched_str = datetime.fromisoformat(item["scheduled_at"]).strftime("%d %b %Y, %I:%M %p")
            except Exception:
                sched_str = item.get("scheduled_at", "")

            rc1, rc2, rc3 = st.columns([4, 1.2, 0.8])
            with rc1:
                st.markdown(
                    f"""
                    <div style="background:{bg}; border:1.5px solid {border}; border-radius:8px; padding:0.6rem 0.85rem; margin-bottom:0.4rem;">
                        <span style="font-weight:800; font-size:0.85rem;">{badge} | {item['title']}</span>
                        <span style="font-size:0.78rem; color:#475569;"> — Scheduled: {sched_str}</span><br>
                        <span style="font-size:0.82rem; color:#1e293b;">{item['message']}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            with rc2:
                st.link_button("📲 WhatsApp", build_whatsapp_link(item.get("phone", ""), f"{item['title']}: {item['message']}"), use_container_width=True)
            with rc3:
                if st.button("✅ Done / Cancel", key=f"log_dismiss_{item['id']}", use_container_width=True):
                    if item.get("revisit_at"):
                        cancel_or_complete_visit(device_id, item.get("pond_name", ""), item["revisit_at"])
                    else:
                        dismiss_reminder(device_id, item["id"])
                    st.rerun()

    st.markdown("---")

    df = load_farm_logs(device_id)

    if df.empty:
        st.info(
            "📋 No records yet. Go to **Water Quality Check**, **Morning Oxygen**, or "
            "**Daily Feeding Guide** and press the check button — your results will be "
            "automatically saved here."
        )
        return

    # ── Latest Color Health Meter ──────────────────────────────────────────────
    latest_do = float(df["do_mg_l"].dropna().iloc[0]) if "do_mg_l" in df.columns and df["do_mg_l"].notna().any() else None
    latest_nh3 = float(df["nh3_mg_l"].dropna().iloc[0]) if "nh3_mg_l" in df.columns and df["nh3_mg_l"].notna().any() else None
    latest_ph = float(df["ph"].dropna().iloc[0]) if "ph" in df.columns and df["ph"].notna().any() else None
    latest_temp = float(df["temp_c"].dropna().iloc[0]) if "temp_c" in df.columns and df["temp_c"].notna().any() else None
    if any(v is not None for v in (latest_do, latest_nh3, latest_ph, latest_temp)):
        render_health_color_meter(
            do_mg_l=latest_do,
            nh3_mg_l=latest_nh3,
            ph=latest_ph,
            temp_c=latest_temp,
            title="🎨 Latest Logged Water & Fish Health (Color Status)",
        )
        st.markdown("<br>", unsafe_allow_html=True)

    # ── Summary strip ──────────────────────────────────────────────────────────
    total = len(df)
    pages_checked = df["page"].nunique() if "page" in df.columns else "—"
    last_check = df["timestamp"].iloc[0] if "timestamp" in df.columns else "—"

    s1, s2, s3 = st.columns(3)
    s1.metric("Total Pond Checks", total)
    s2.metric("Types of Checks", pages_checked)
    s3.metric("Last Check", str(last_check)[:16])

    st.markdown("---")

    # ── Trend charts ──────────────────────────────────────────────────────────
    chart_cols = ["do_mg_l", "nh3_mg_l", "rec_feed_kg", "temp_c", "ph"]
    available = [c for c in chart_cols if c in df.columns and df[c].notna().any()]

    if available:
        st.subheader("📈 Your Pond Trends Over Time")
        # Reverse for chronological order in chart
        chart_df = df[["timestamp"] + available].copy().iloc[::-1].reset_index(drop=True)
        chart_df["timestamp"] = pd.to_datetime(chart_df["timestamp"], errors="coerce")

        label_map = {
            "do_mg_l": "Morning Oxygen (mg/L)",
            "nh3_mg_l": "Toxic Ammonia NH3 (mg/L)",
            "rec_feed_kg": "Recommended Feed (kg)",
            "temp_c": "Water Temperature (°C)",
            "ph": "Water pH",
        }

        tc1, tc2 = st.columns(2)
        pairs = [(available[i], available[i + 1]) for i in range(0, len(available) - 1, 2)]
        leftovers = available[len(pairs) * 2:]

        for col_a, col_b in pairs:
            with tc1:
                sub = chart_df[["timestamp", col_a]].dropna()
                if not sub.empty:
                    st.markdown(f"**{label_map.get(col_a, col_a)}**")
                    st.line_chart(sub.set_index("timestamp")[col_a])
            with tc2:
                sub = chart_df[["timestamp", col_b]].dropna()
                if not sub.empty:
                    st.markdown(f"**{label_map.get(col_b, col_b)}**")
                    st.line_chart(sub.set_index("timestamp")[col_b])

        for col in leftovers:
            sub = chart_df[["timestamp", col]].dropna()
            if not sub.empty:
                st.markdown(f"**{label_map.get(col, col)}**")
                st.line_chart(sub.set_index("timestamp")[col])

    st.markdown("---")

    # ── Full record table ─────────────────────────────────────────────────────
    st.subheader("📋 All Your Pond Check Records")

    display_cols = {
        "timestamp": "Date & Time",
        "page": "Check Type",
        "temp_c": "Temp (°C)",
        "ph": "pH",
        "do_mg_l": "Oxygen (mg/L)",
        "tan_mg_l": "Ammonia TAN",
        "nh3_mg_l": "Toxic NH3 (mg/L)",
        "nh3_tier": "Safety Tier",
        "ox_status": "Oxygen Status",
        "rec_feed_kg": "Rec. Feed (kg)",
        "fish_weight_g": "Fish Weight (g)",
        "pred_weight_g": "Next Wt (g)",
    }
    show_cols = [c for c in display_cols if c in df.columns]
    show_df = df[show_cols].rename(columns=display_cols)

    # Colour-code the Safety Tier column
    def _tier_style(val):
        colours = {
            "OPTIMAL": "background-color: #d1fae5; color: #065f46;",
            "CAUTION": "background-color: #fef9c3; color: #854d0e;",
            "ELEVATED": "background-color: #ffedd5; color: #9a3412;",
            "CRITICAL": "background-color: #fee2e2; color: #991b1b;",
            "EXTREME":  "background-color: #fce7f3; color: #9d174d;",
        }
        return colours.get(str(val).upper(), "")

    styled = show_df.style.applymap(_tier_style, subset=["Safety Tier"] if "Safety Tier" in show_df.columns else [])
    st.dataframe(styled, use_container_width=True, height=400)

    # Download button
    csv_bytes = show_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Download My Farm Records (CSV)",
        data=csv_bytes,
        file_name=f"my_farm_logs_{device_id[:8]}.csv",
        mime="text/csv",
    )

    st.markdown("---")
    st.caption(
        "📌 These records are stored only on this computer in the `local_farm_logs/` folder. "
        "They are NOT sent to any server. Your farm data stays private."
    )

    # Clear logs section (behind expander for safety)
    with st.expander("⚠️ Clear All My Records (Cannot be undone)", expanded=False):
        st.warning("This will permanently delete all your farm log records from this device.")
        if st.button("🗑️ Yes, Delete All My Records", type="primary"):
            log_path = _LOGS_DIR / f"farm_log_{device_id}.csv"
            if log_path.exists():
                log_path.unlink()
                st.success("✅ All your records have been cleared.")
                st.rerun()


if __name__ == "__main__" or "streamlit" in __name__:
    render_page()
