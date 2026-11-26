"""Reusable UI components for Revisit & Water Change Reminders."""

from datetime import datetime, date, time, timedelta
from typing import Optional
import streamlit as st

from app.core.farm_logger import get_device_id, log_farm_entry
from app.core.pond_manager import load_ponds
from app.core.reminders import (
    schedule_revisit_and_water_reminders,
    get_active_reminders,
    mark_reminder_notified,
    dismiss_reminder,
    cancel_or_complete_visit,
    send_windows_toast,
    build_whatsapp_link,
    build_ics_calendar,
)


def render_sidebar_due_alerts() -> None:
    """Render any due revisit / water change reminders in the sidebar, pop Windows toast, and auto-send WhatsApp."""
    device_id = get_device_id()
    active = get_active_reminders(device_id)
    due = active["due"]
    upcoming = active["upcoming"]

    if due:
        st.markdown("### 🔔 Active Farm Alerts")
        for item in due[:3]:
            bg = "#fef2f2" if item.get("urgency") == "CRITICAL" or item.get("kind") == "VISIT_TIME" else "#fffbeb"
            border = "#ef4444" if bg == "#fef2f2" else "#f59e0b"
            st.markdown(
                f"""
                <div style="background-color: {bg}; border: 1.5px solid {border}; border-radius: 8px; padding: 0.6rem 0.75rem; margin-bottom: 0.5rem; font-size: 0.78rem; color: #1e293b;">
                    <strong>{item['title']}</strong><br>
                    {item['message']}
                </div>
                """,
                unsafe_allow_html=True,
            )
            if not item.get("notified"):
                # Send Windows toast at scheduled visit time
                st.toast(f"[{item.get('pond_name', 'Pond')}] {item['title']}: {item['message']}", icon="🔔")
                send_windows_toast(f"[{item.get('pond_name', 'Pond')}] {item['title']}", item["message"])
                mark_reminder_notified(device_id, item["id"])

            wa_msg = f"🐟 {item.get('pond_name', 'Pond')} Alert ({item['title']}): {item['message']}"
            wa_link = build_whatsapp_link(item.get("phone", ""), wa_msg)
            sc_a, sc_b = st.columns(2)
            with sc_a:
                st.link_button("📲 WhatsApp", wa_link, use_container_width=True)
            with sc_b:
                if st.button("✓ Done", key=f"side_dismiss_{item['id']}", use_container_width=True):
                    dismiss_reminder(device_id, item["id"])
                    st.rerun()

    elif upcoming:
        next_item = upcoming[0]
        try:
            sched_str = datetime.fromisoformat(next_item["scheduled_at"]).strftime("%d %b, %I:%M %p")
        except Exception:
            sched_str = next_item.get("scheduled_at", "")
        st.markdown(
            f"""
            <div style="background-color: #eff6ff; border: 1px solid #bfdbfe; border-radius: 8px; padding: 0.55rem 0.75rem; margin-bottom: 0.75rem; font-size: 0.78rem; color: #1e3a8a;">
                <strong>🗓️ Next Reminder:</strong><br>
                {next_item['title']}<br>
                <span style="color: #2563eb;">At {sched_str}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_revisit_scheduler_inputs(default_days: int = 14, key_prefix: str = "p") -> dict:
    """Render Pond Name, Next Revisit Date & Time, and optional WhatsApp number inside a form."""
    st.markdown("**📅 Revisit & Water-Change Reminder**")
    r_c1, r_c2 = st.columns(2)
    with r_c1:
        pond_name = st.text_input("Pond Name / ID:", value="Pond 1", key=f"{key_prefix}_pond")
        revisit_date = st.date_input(
            "Next Revisit Date:",
            value=date.today() + timedelta(days=default_days),
            min_value=date.today(),
            key=f"{key_prefix}_rev_date",
        )
    with r_c2:
        revisit_time = st.time_input(
            "Revisit Time:",
            value=time(7, 0),
            key=f"{key_prefix}_rev_time",
        )
        phone = st.text_input(
            "Mobile / WhatsApp (Optional):",
            value="",
            placeholder="e.g. 919876543210",
            key=f"{key_prefix}_phone",
            help="Optional: used to create a 1-click WhatsApp reminder message.",
        )

    enable_reminders = st.checkbox(
        "🔔 Schedule alerts (notification at creation & visit time)",
        value=True,
        key=f"{key_prefix}_enable_rem",
    )
    return {
        "pond_name": pond_name,
        "revisit_dt": datetime.combine(revisit_date, revisit_time),
        "phone": phone,
        "enable_reminders": enable_reminders,
    }


def trigger_and_display_scheduled_reminders(
    sched_info: dict,
    nh3_mg_l: Optional[float] = None,
    do_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    key_prefix: str = "p",
) -> None:
    """Save reminders, send immediate creation notification, and display confirmation."""
    if not sched_info.get("enable_reminders"):
        return

    device_id = get_device_id()
    created = schedule_revisit_and_water_reminders(
        device_id=device_id,
        pond_name=sched_info["pond_name"],
        revisit_dt=sched_info["revisit_dt"],
        nh3_mg_l=nh3_mg_l,
        do_mg_l=do_mg_l,
        ph=ph,
        phone=sched_info.get("phone", ""),
        next_feed_kg=sched_info.get("next_feed_kg"),
    )

    visit_rem = next((x for x in created if x["kind"] == "VISIT_TIME"), created[0])
    water_rem = next((x for x in created if x["kind"] == "WATER_CHANGE"), created[-1])
    visit_dt_str = datetime.fromisoformat(visit_rem["scheduled_at"]).strftime("%d %b %Y, %I:%M %p")
    next_feed_val = sched_info.get("next_feed_kg")
    feed_line = f"\n- 🥣 **Feed to Bring Next Time:** {next_feed_val:.1f} kg" if next_feed_val is not None else ""

    st.success(
        f"🔔 **Schedule Created for {sched_info['pond_name']}:**\n"
        f"- 🐟 **Visit Date & Time:** {visit_dt_str}"
        f"{feed_line}\n"
        f"- 💧 **Water Change:** {water_rem.get('label', 'Scheduled')}\n\n"
        f"📲 Notifications will be sent now (confirmation) and at the scheduled visit time."
    )

    # ── IMMEDIATE CREATION NOTIFICATION (Toast + WhatsApp) ──
    feed_short = f" Bring {next_feed_val:.1f} kg feed." if next_feed_val is not None else ""
    creation_msg = (
        f"✅ Pond visit scheduled for {sched_info['pond_name']} on "
        f"{sched_info['revisit_dt'].strftime('%d %b %Y at %I:%M %p')}.{feed_short} "
        f"You will be reminded at the visit time."
    )
    send_windows_toast(
        f"✅ Visit Scheduled: {sched_info['pond_name']}",
        creation_msg,
    )
    st.toast(f"✅ Visit scheduled for {sched_info['pond_name']} on {visit_dt_str}", icon="🔔")

    # ── IMMEDIATE WHATSAPP CREATION MESSAGE ──
    wa_feed = f"\n• Feed to Bring: {next_feed_val:.1f} kg" if next_feed_val is not None else ""
    wa_creation = (
        f"🐟 Fish Farm Schedule Confirmed!\n"
        f"• Pond: {sched_info['pond_name']}\n"
        f"• Next Visit: {sched_info['revisit_dt'].strftime('%d %b %Y at %I:%M %p')}"
        f"{wa_feed}\n"
        f"• Water Change: {water_rem['message']}\n"
        f"You will get a reminder at the visit time."
    )
    wa_url = build_whatsapp_link(sched_info.get("phone", ""), wa_creation)
    ics_data = build_ics_calendar(created)

    b1, b2 = st.columns(2)
    with b1:
        st.link_button("📲 Send Confirmation to WhatsApp", wa_url, use_container_width=True)
    with b2:
        st.download_button(
            "📆 Add to Phone/PC Calendar (.ics)",
            data=ics_data,
            file_name=f"pond_reminders_{sched_info['pond_name'].replace(' ', '_')}.ics",
            mime="text/calendar",
            key=f"{key_prefix}_ics_{created[0]['id']}",
            use_container_width=True,
        )


def compute_appropriate_revisit(
    do_mg_l: Optional[float] = None,
    nh3_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    temp_c: Optional[float] = None,
    feed_kg: Optional[float] = None,
    planned_hours: int = 6,
) -> dict:
    """Predict appropriate next visit (in hours) based on 3-times-a-day feeding & water safety."""
    now_dt = datetime.now()

    # 1. Predict safe next visit in hours (3 meals/day = every 6-8 hours when healthy)
    if (nh3_mg_l is not None and nh3_mg_l >= 0.10) or (do_mg_l is not None and do_mg_l < 2.5):
        rec_hours = 2
        water_change_text = "NOW (Within 1–2 hrs — Exchange 20–25% water)"
        feed_visit_text = "Within 2–4 hrs (Hold feed & recheck oxygen recovery)"
        time_window = "Urgent Recheck in 2 Hours"
        condition_reason = "Critical water/oxygen stress detected."
    elif (nh3_mg_l is not None and nh3_mg_l >= 0.05) or (do_mg_l is not None and do_mg_l < 3.5) or (ph is not None and (ph < 6.5 or ph > 8.8)) or (temp_c is not None and temp_c >= 33.0):
        rec_hours = 4
        water_change_text = "Within 24 Hours (15% fresh water exchange)"
        feed_visit_text = "Within 4–6 Hours (Give reduced feed & recheck oxygen)"
        time_window = "Next Check in 4 Hours"
        condition_reason = "Moderate water stress — revisit within 4–6 hrs."
    else:
        heavy_feed = feed_kg is not None and feed_kg >= 35.0
        rec_hours = 6
        water_change_days = 7 if heavy_feed else 14
        water_change_text = f"In {water_change_days} days ({(now_dt + timedelta(days=water_change_days)).strftime('%d %b %Y')}) — 10–15% refresh"
        feed_visit_text = "Within 6–8 Hours (3 meals/day: Morning, Mid-Day & Evening)"
        time_window = "Morning 07:00 AM • Mid-Day 01:00 PM • Evening 05:30 PM"
        condition_reason = "Fish need feeding 3 times a day (every 6–8 hours)."

    # 2. Color verdict on farmer's planned_hours (3 meals/day rule)
    if planned_hours > 12 or (rec_hours <= 4 and planned_hours > rec_hours):
        urgency = "CRITICAL (RED)"
        color = "#dc2626"
        bg = "#fef2f2"
        if planned_hours > 12:
            gap_warning = f"🔴 DANGER: Waiting {planned_hours} hours is TOO LONG! Fish must be fed 3 times a day (every 6–8 hrs). Recommended: within {rec_hours} hrs."
        else:
            gap_warning = f"🔴 DANGER: {condition_reason} Do not wait {planned_hours} hrs — visit within {rec_hours} hrs!"
    elif planned_hours > 8:
        urgency = "CAUTION (YELLOW)"
        color = "#d97706"
        bg = "#fffbeb"
        gap_warning = f"🟡 CAUTION: {planned_hours} hours exceeds the 6–8 hr feeding gap (3 meals/day). Recommended visit: within {rec_hours} hrs."
    else:
        urgency = "SAFE (GREEN)"
        color = "#059669"
        bg = "#ecfdf5"
        gap_warning = f"🟢 GOOD PLAN: Visiting within {planned_hours} hours matches the 3-times-a-day feeding & check schedule."

    rec_dt = now_dt + timedelta(hours=rec_hours)
    return {
        "hours": rec_hours,
        "days": max(1, round(rec_hours / 24)),
        "date": rec_dt.date(),
        "time": rec_dt.time().replace(second=0, microsecond=0),
        "water_change_text": water_change_text,
        "feed_visit_text": feed_visit_text,
        "time_window": time_window,
        "urgency": urgency,
        "color": color,
        "bg": bg,
        "reason": gap_warning,
    }


def render_next_visit_advisor_box(
    do_mg_l: Optional[float] = None,
    nh3_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    temp_c: Optional[float] = None,
    feed_kg: Optional[float] = None,
    key_prefix: str = "p",
) -> int:
    """Box 2: Separate Next Visit Check box (in Hours) predicting when to visit for feed & water change."""
    with st.container(border=True):
        st.markdown("#### 2️⃣ Next Visit Check (Hours Scale)")
        with st.form(f"{key_prefix}_next_visit_form"):
            planned_hours = st.slider(
                "Within how many hours do you plan to visit next?",
                min_value=1,
                max_value=48,
                value=min(48, st.session_state.get(f"{key_prefix}_planned_hours", 6)),
                step=1,
                key=f"{key_prefix}_slider_hours",
            )
            st.caption(f"⏱️ Selected: **{planned_hours} hours** (3 meals/day = every 6–8 hrs)")
            check_visit_btn = st.form_submit_button(
                "🔍 Check Appropriate Next Visit Time",
                use_container_width=True,
            )

        st.session_state[f"{key_prefix}_planned_hours"] = planned_hours
        advice = compute_appropriate_revisit(
            do_mg_l=do_mg_l,
            nh3_mg_l=nh3_mg_l,
            ph=ph,
            temp_c=temp_c,
            feed_kg=feed_kg,
            planned_hours=planned_hours,
        )
        st.session_state[f"{key_prefix}_suggested_date"] = advice["date"]

        if check_visit_btn or f"{key_prefix}_visit_checked" in st.session_state:
            st.session_state[f"{key_prefix}_visit_checked"] = True
            st.markdown(
                f"""
                <div style="background-color: {advice['bg']}; border: 2px solid {advice['color']}; border-radius: 8px; padding: 0.8rem 0.95rem; margin-top: 0.45rem;">
                    <div style="font-weight: 800; color: {advice['color']}; font-size: 0.95rem;">
                        {advice['reason']}
                    </div>
                    <hr style="margin: 0.45rem 0; border-color: {advice['color']}33;">
                    <div style="font-size: 0.84rem; color: #1e293b; line-height: 1.5;">
                        <strong>🥣 Visit for Fish Feed & Check:</strong> {advice['feed_visit_text']}<br>
                        <strong>💧 When to Change Water:</strong> {advice['water_change_text']}<br>
                        <strong>⏰ Best Time Window:</strong> {advice['time_window']}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    return max(1, round(planned_hours / 24))


def render_schedule_revisit_box(
    nh3_mg_l: Optional[float] = None,
    do_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    default_days: int = 14,
    key_prefix: str = "p",
) -> None:
    """Box 3: Separate Schedule Day & Time box for 1-day, 30-min, and water change alerts."""
    suggested_date = st.session_state.get(
        f"{key_prefix}_suggested_date",
        date.today() + timedelta(days=default_days),
    )

    with st.container(border=True):
        st.markdown("#### 3️⃣ Schedule Revisit Day, Time & Alerts")
        device_id = get_device_id()
        saved_ponds = [p["pond_id"] for p in load_ponds(device_id)]
        pond_default = st.session_state.get(
            "active_selected_pond",
            st.session_state.get(f"{key_prefix}_selected_pond", saved_ponds[0] if saved_ponds else "Pond 1"),
        )

        with st.form(f"{key_prefix}_schedule_form"):
            sc1, sc2 = st.columns(2)
            with sc1:
                if saved_ponds:
                    idx = saved_ponds.index(pond_default) if pond_default in saved_ponds else 0
                    pond_name = st.selectbox("Select Pond:", options=saved_ponds, index=idx, key=f"{key_prefix}_sched_pond_sel")
                else:
                    pond_name = st.text_input("Pond Name / ID:", value=pond_default, key=f"{key_prefix}_sched_pond")
                revisit_date = st.date_input(
                    "Choose Revisit Day:",
                    value=suggested_date,
                    min_value=date.today(),
                    key=f"{key_prefix}_sched_date",
                )
            with sc2:
                revisit_time = st.time_input(
                    "Choose Revisit Time:",
                    value=time(7, 0),
                    key=f"{key_prefix}_sched_time",
                )
                phone = st.text_input(
                    "Mobile / WhatsApp (Optional):",
                    value="",
                    placeholder="e.g. 919876543210",
                    key=f"{key_prefix}_sched_phone",
                )

            sched_btn = st.form_submit_button(
                "🔔 Schedule Revisit & Get Notified",
                use_container_width=True,
            )

        if sched_btn:
            sched_info = {
                "pond_name": pond_name,
                "revisit_dt": datetime.combine(revisit_date, revisit_time),
                "phone": phone,
                "enable_reminders": True,
            }
            trigger_and_display_scheduled_reminders(
                sched_info,
                nh3_mg_l=nh3_mg_l,
                do_mg_l=do_mg_l,
                ph=ph,
                key_prefix=key_prefix,
            )

        # Show active scheduled visits with Complete / Cancel button
        active = get_active_reminders(device_id)
        all_active = active["due"] + active["upcoming"]
        visits = {}
        for item in all_active:
            v_key = (item.get("pond_name", "Pond"), item.get("revisit_at", ""))
            if v_key[1] and v_key not in visits:
                visits[v_key] = item
        if visits:
            st.markdown("---")
            st.markdown("**📋 Scheduled Visits (Cancel / Complete when done):**")
            for (v_pond, v_rev), _ in list(visits.items())[:4]:
                try:
                    v_str = datetime.fromisoformat(v_rev).strftime("%d %b %Y, %I:%M %p")
                except Exception:
                    v_str = v_rev
                vc1, vc2 = st.columns([3, 1.3])
                with vc1:
                    st.caption(f"🗓️ **{v_pond}** — {v_str}")
                with vc2:
                    if st.button("✅ Done / Cancel", key=f"{key_prefix}_cancel_{v_pond}_{v_rev}", use_container_width=True):
                        cancel_or_complete_visit(device_id, v_pond, v_rev)
                        st.success(f"Visit for {v_pond} marked completed & alerts cancelled.")
                        st.rerun()


def compute_auto_next_visit_and_feed(
    do_mg_l: float,
    temp_c: float,
    rec_feed_kg: float,
    base_feed_kg: float,
    nh3_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    now: Optional[datetime] = None,
) -> dict:
    """Automatically predict when the next visit should be (3 meals/day) and how much feed to bring."""
    now = now or datetime.now()

    if (nh3_mg_l is not None and nh3_mg_l >= 0.10) or do_mg_l < 2.5:
        hours_until = 2
        revisit_dt = (now + timedelta(hours=2)).replace(minute=0, second=0, microsecond=0)
        next_feed_kg = 0.0
        urgency = "CRITICAL (RED)"
        color = "#dc2626"
        bg = "#fef2f2"
        reason = "🔴 Critical oxygen/water stress — recheck pond in 2 hours. Do NOT bring feed until oxygen recovers."
        water_text = "Exchange 20–25% water TODAY + run aerators"
    elif (nh3_mg_l is not None and nh3_mg_l >= 0.05) or do_mg_l < 3.5 or temp_c >= 33.0:
        hours_until = 4
        revisit_dt = (now + timedelta(hours=4)).replace(minute=0, second=0, microsecond=0)
        daily_feed = rec_feed_kg if rec_feed_kg > 0 else base_feed_kg * 0.5
        next_feed_kg = round(max(0.0, daily_feed / 3.0), 1)
        urgency = "CAUTION (YELLOW)"
        color = "#d97706"
        bg = "#fffbeb"
        reason = f"🟡 Moderate water stress — next visit in 4 hours ({revisit_dt.strftime('%d %b, %I:%M %p')}) with light meal."
        water_text = "Plan 15% fresh water exchange within 24 hours"
    else:
        # Healthy pond: 3 meals/day (Morning 7 AM, Mid-Day 1 PM, Evening 5:30 PM)
        daily_feed = rec_feed_kg if rec_feed_kg > 0 else base_feed_kg
        hr = now.hour
        if hr < 11:
            revisit_dt = now.replace(hour=13, minute=0, second=0, microsecond=0)
            meal_label = "Mid-Day Feed (1:00 PM)"
            next_feed_kg = round(daily_feed * 0.40, 1)
        elif hr < 16:
            revisit_dt = now.replace(hour=17, minute=30, second=0, microsecond=0)
            meal_label = "Evening Feed (5:30 PM)"
            next_feed_kg = round(daily_feed * 0.30, 1)
        else:
            revisit_dt = (now + timedelta(days=1)).replace(hour=7, minute=0, second=0, microsecond=0)
            meal_label = "Morning Feed (7:00 AM)"
            next_feed_kg = round(daily_feed * 0.30, 1)
        hours_until = max(1, round((revisit_dt - now).total_seconds() / 3600.0))
        urgency = "SAFE (GREEN)"
        color = "#059669"
        bg = "#ecfdf5"
        reason = f"🟢 Healthy (3 meals/day) — next visit for {meal_label} on {revisit_dt.strftime('%d %b, %I:%M %p')}."
        water_text = "Routine 10–15% fresh water top-up every 7–14 days"

    return {
        "hours_until": hours_until,
        "revisit_dt": revisit_dt,
        "next_feed_kg": next_feed_kg,
        "urgency": urgency,
        "color": color,
        "bg": bg,
        "reason": reason,
        "water_text": water_text,
    }


def render_record_feed_and_auto_schedule_box(
    do_mg_l: float,
    temp_c: float,
    rec_feed_kg: float,
    base_feed_kg: float,
    fish_weight_g: float,
    nh3_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    key_prefix: str = "feed",
) -> dict:
    """Record actual feed put today, auto-predict next visit & feed needed, and schedule it."""
    auto_plan = compute_auto_next_visit_and_feed(
        do_mg_l=do_mg_l,
        temp_c=temp_c,
        rec_feed_kg=rec_feed_kg,
        base_feed_kg=base_feed_kg,
        nh3_mg_l=nh3_mg_l,
        ph=ph,
    )

    device_id = get_device_id()
    saved_ponds = [p["pond_id"] for p in load_ponds(device_id)]
    pond_default = st.session_state.get(
        "active_selected_pond",
        st.session_state.get(f"{key_prefix}_selected_pond", saved_ponds[0] if saved_ponds else "Pond 1"),
    )

    with st.container(border=True):
        st.markdown("#### 3️⃣ Record Today's Feed & Schedule Next Visit")
        st.markdown(
            f"""
            <div style="background-color: {auto_plan['bg']}; border: 1.5px solid {auto_plan['color']}; border-radius: 10px; padding: 0.8rem 0.95rem; margin-bottom: 0.75rem;">
                <div style="font-weight: 800; color: {auto_plan['color']}; font-size: 0.92rem;">
                    {auto_plan['reason']}
                </div>
                <div style="font-size: 0.85rem; color: #1e293b; margin-top: 0.4rem; line-height: 1.5;">
                    📅 <strong>Auto Next Visit:</strong> {auto_plan['revisit_dt'].strftime('%d %b %Y, %I:%M %p')} (in {auto_plan['hours_until']} hrs)<br>
                    🥣 <strong>Feed to Bring Next Time:</strong> {auto_plan['next_feed_kg']:.1f} kg<br>
                    💧 <strong>Water Care:</strong> {auto_plan['water_text']}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.form(f"{key_prefix}_auto_record_schedule_form"):
            rc1, rc2 = st.columns(2)
            with rc1:
                if saved_ponds:
                    idx = saved_ponds.index(pond_default) if pond_default in saved_ponds else 0
                    pond_name = st.selectbox("Pond:", options=saved_ponds, index=idx, key=f"{key_prefix}_auto_pond_sel")
                else:
                    pond_name = st.text_input("Pond Name / ID:", value=pond_default, key=f"{key_prefix}_auto_pond")
                feed_given_today = st.number_input(
                    "🥣 Actual Feed Put Today (kg):",
                    min_value=0.0,
                    max_value=2000.0,
                    value=float(round(rec_feed_kg, 1)),
                    step=0.5,
                    format="%.1f",
                    key=f"{key_prefix}_actual_given",
                )
            with rc2:
                next_feed_to_bring = st.number_input(
                    "📦 Feed Needed Next Visit (kg):",
                    min_value=0.0,
                    max_value=2000.0,
                    value=float(auto_plan["next_feed_kg"]),
                    step=0.5,
                    format="%.1f",
                    key=f"{key_prefix}_next_bring",
                )
                phone = st.text_input(
                    "Mobile / WhatsApp (Optional):",
                    value="",
                    placeholder="e.g. 919876543210",
                    key=f"{key_prefix}_auto_phone",
                )

            submit_btn = st.form_submit_button(
                "✅ Record Feed Given & Schedule Next Visit",
                use_container_width=True,
            )

        if submit_btn:
            # 1. Record today's actual feed put into farm logs
            try:
                log_farm_entry(
                    device_id=device_id,
                    page="feeding_recorded",
                    inputs={
                        "temp_c": temp_c,
                        "do_mg_l": do_mg_l,
                        "fish_weight_g": fish_weight_g,
                        "feed_kg": feed_given_today,
                        "revisit_days": max(1, round(auto_plan["hours_until"] / 24)),
                    },
                    results={
                        "rec_feed_kg": feed_given_today,
                        "pond_name": pond_name,
                        "next_visit_at": auto_plan["revisit_dt"].strftime("%Y-%m-%d %H:%M"),
                        "next_feed_kg": next_feed_to_bring,
                    },
                )
            except Exception:
                pass

            # 2. Schedule the reminder with exact Date, Time, and Feed Amount
            sched_info = {
                "pond_name": pond_name,
                "revisit_dt": auto_plan["revisit_dt"],
                "phone": phone,
                "enable_reminders": True,
                "next_feed_kg": next_feed_to_bring,
            }
            trigger_and_display_scheduled_reminders(
                sched_info,
                nh3_mg_l=nh3_mg_l,
                do_mg_l=do_mg_l,
                ph=ph,
                key_prefix=f"{key_prefix}_auto",
            )

        # Active scheduled visits with Done / Cancel button
        active = get_active_reminders(device_id)
        all_active = active["due"] + active["upcoming"]
        visits = {}
        for item in all_active:
            v_key = (item.get("pond_name", "Pond"), item.get("revisit_at", ""))
            if v_key[1] and v_key not in visits:
                visits[v_key] = item
        if visits:
            st.markdown("---")
            st.markdown("**📋 Scheduled Visits (Done / Cancel):**")
            for (v_pond, v_rev), v_item in list(visits.items())[:4]:
                try:
                    v_str = datetime.fromisoformat(v_rev).strftime("%d %b %Y, %I:%M %p")
                except Exception:
                    v_str = v_rev
                feed_tag = f" | 🥣 {v_item['next_feed_kg']:.1f} kg" if v_item.get("next_feed_kg") is not None else ""
                vc1, vc2 = st.columns([3, 1.3])
                with vc1:
                    st.caption(f"🗓️ **{v_pond}** — {v_str}{feed_tag}")
                with vc2:
                    if st.button("✅ Done / Cancel", key=f"{key_prefix}_autocancel_{v_pond}_{v_rev}", use_container_width=True):
                        cancel_or_complete_visit(device_id, v_pond, v_rev)
                        st.success(f"Visit for {v_pond} completed & removed.")
                        st.rerun()

    return auto_plan
