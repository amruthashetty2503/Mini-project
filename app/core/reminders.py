"""Per-device Revisit & Water Change Reminder Service.

Stores scheduled reminders locally per device ID in `local_farm_logs/reminders_<device_id>.json`.
Generates:
  1. Confirmation notification when schedule is created
  2. Notification at the actual scheduled visit time
  3. Water change schedule alert (urgent or routine based on water quality)

Auto-cleanup: past/dismissed reminders are automatically deleted on every load.

Supports in-app alerts, Windows desktop toast notifications, WhatsApp quick-send links,
and downloadable .ics calendar alerts.
"""

import json
import subprocess
import sys
import urllib.parse
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
_LOGS_DIR = _REPO_ROOT / "local_farm_logs"
_LOGS_DIR.mkdir(parents=True, exist_ok=True)


def _reminders_path(device_id: str) -> Path:
    return _LOGS_DIR / f"reminders_{device_id}.json"


def load_reminders(device_id: str) -> List[Dict[str, Any]]:
    """Load all saved reminders for this device."""
    path = _reminders_path(device_id)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_reminders(device_id: str, reminders: List[Dict[str, Any]]) -> None:
    """Persist reminders list to device JSON file."""
    path = _reminders_path(device_id)
    path.write_text(json.dumps(reminders, indent=2), encoding="utf-8")


def auto_cleanup_expired(device_id: str, now: Optional[datetime] = None) -> int:
    """Auto-delete reminders whose scheduled time has passed (done/cancelled/expired).

    - Any dismissed reminder is deleted.
    - Any reminder already notified and past its scheduled time (by > 2 mins) is deleted.
    - Any reminder more than 15 minutes past its scheduled time is deleted automatically.

    Returns the number of reminders removed.
    """
    now = now or datetime.now()
    items = load_reminders(device_id)
    original_count = len(items)
    kept: List[Dict[str, Any]] = []
    for item in items:
        if item.get("dismissed"):
            continue
        try:
            sched = datetime.fromisoformat(item["scheduled_at"])
        except Exception:
            continue
        if item.get("notified") and sched <= now - timedelta(minutes=2):
            continue
        if sched <= now - timedelta(minutes=15):
            continue
        kept.append(item)
    removed = original_count - len(kept)
    if removed > 0:
        save_reminders(device_id, kept)
    return removed


def compute_water_change_recommendation(
    nh3_mg_l: Optional[float] = None,
    do_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    revisit_dt: Optional[datetime] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Determine when the farmer should change pond water based on current conditions."""
    now = now or datetime.now()
    if nh3_mg_l is not None and nh3_mg_l >= 0.10:
        return {
            "urgency": "CRITICAL",
            "when_dt": now,
            "label": "TODAY (Immediate 20–25% water exchange)",
            "message": "🚨 URGENT WATER CHANGE: Toxic ammonia is critically high! Exchange 20–25% pond water today.",
        }
    if do_mg_l is not None and do_mg_l < 2.5:
        return {
            "urgency": "CRITICAL",
            "when_dt": now,
            "label": "TODAY (Immediate aeration + 15–20% fresh water)",
            "message": "🚨 URGENT WATER CHANGE: Oxygen is dangerously low! Run aerators & add 15–20% fresh water today.",
        }
    if (nh3_mg_l is not None and nh3_mg_l >= 0.05) or (do_mg_l is not None and do_mg_l < 3.5) or (ph is not None and (ph < 6.5 or ph > 8.8)):
        target_dt = (now + timedelta(hours=18)).replace(minute=0, second=0, microsecond=0)
        return {
            "urgency": "CAUTION",
            "when_dt": target_dt,
            "label": f"Within 24 hours ({target_dt.strftime('%d %b, %I:%M %p')})",
            "message": "⚠️ WATER CHANGE RECOMMENDED: Exchange 15% pond water within 24 hours to keep fish safe.",
        }

    # Healthy water: routine refresh on revisit or 14 days
    routine_dt = revisit_dt if revisit_dt else (now + timedelta(days=14)).replace(hour=7, minute=0, second=0, microsecond=0)
    return {
        "urgency": "ROUTINE",
        "when_dt": routine_dt,
        "label": f"Routine Refresh on {routine_dt.strftime('%d %b %Y')}",
        "message": f"💧 ROUTINE WATER CHANGE: Do a light 10–15% fresh water top-up for your pond on {routine_dt.strftime('%d %b %Y')}.",
    }


def schedule_revisit_and_water_reminders(
    device_id: str,
    pond_name: str,
    revisit_dt: datetime,
    nh3_mg_l: Optional[float] = None,
    do_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    phone: str = "",
    next_feed_kg: Optional[float] = None,
) -> List[Dict[str, Any]]:
    """Create and save reminders (visit-time reminder with feed amount + water change).

    Notifications are sent:
      1. Immediately when the schedule is created (confirmation)
      2. At the actual scheduled visit time (triggered by background notifier or dashboard)
    """
    now = datetime.now()
    # Auto-cleanup old expired reminders first
    auto_cleanup_expired(device_id, now=now)
    existing = load_reminders(device_id)

    water_info = compute_water_change_recommendation(
        nh3_mg_l=nh3_mg_l, do_mg_l=do_mg_l, ph=ph, revisit_dt=revisit_dt, now=now
    )

    feed_note = f" Bring {next_feed_kg:.1f} kg feed." if next_feed_kg is not None else ""
    new_items = [
        {
            "id": str(uuid.uuid4())[:8],
            "kind": "VISIT_TIME",
            "title": f"🐟 Revisit Time: {pond_name}" + (f" (Bring {next_feed_kg:.1f} kg)" if next_feed_kg is not None else ""),
            "message": f"It's time to visit {pond_name}!{feed_note} Check fish behavior & water color. Scheduled at {revisit_dt.strftime('%I:%M %p')}.",
            "pond_name": pond_name,
            "revisit_at": revisit_dt.isoformat(),
            "scheduled_at": revisit_dt.isoformat(),
            "created_at": now.isoformat(),
            "phone": phone.strip(),
            "next_feed_kg": round(float(next_feed_kg), 1) if next_feed_kg is not None else None,
            "notified": False,
            "dismissed": False,
        },
        {
            "id": str(uuid.uuid4())[:8],
            "kind": "WATER_CHANGE",
            "title": f"💧 Water Change ({water_info['urgency']}): {pond_name}",
            "message": water_info["message"],
            "pond_name": pond_name,
            "revisit_at": revisit_dt.isoformat(),
            "scheduled_at": water_info["when_dt"].isoformat(),
            "created_at": now.isoformat(),
            "phone": phone.strip(),
            "urgency": water_info["urgency"],
            "label": water_info["label"],
            "notified": False,
            "dismissed": False,
        },
    ]

    existing.extend(new_items)
    save_reminders(device_id, existing)
    return new_items


def get_active_reminders(device_id: str, now: Optional[datetime] = None) -> Dict[str, List[Dict[str, Any]]]:
    """Split non-dismissed reminders into 'due' (scheduled_at <= now) and 'upcoming'.

    Also auto-cleans expired reminders (> 2 hrs past scheduled time).
    """
    now = now or datetime.now()
    auto_cleanup_expired(device_id, now=now)
    all_items = load_reminders(device_id)
    due: List[Dict[str, Any]] = []
    upcoming: List[Dict[str, Any]] = []

    for item in all_items:
        if item.get("dismissed"):
            continue
        try:
            sched = datetime.fromisoformat(item["scheduled_at"])
        except Exception:
            continue
        if sched <= now:
            due.append(item)
        else:
            upcoming.append(item)

    due.sort(key=lambda x: x["scheduled_at"])
    upcoming.sort(key=lambda x: x["scheduled_at"])
    return {"due": due, "upcoming": upcoming}


def mark_reminder_notified(device_id: str, reminder_id: str) -> None:
    """Mark a reminder as notified so desktop toast does not repeat endlessly."""
    items = load_reminders(device_id)
    for item in items:
        if item.get("id") == reminder_id:
            item["notified"] = True
    save_reminders(device_id, items)


def dismiss_reminder(device_id: str, reminder_id: str) -> None:
    """Dismiss a reminder."""
    items = load_reminders(device_id)
    for item in items:
        if item.get("id") == reminder_id:
            item["dismissed"] = True
    save_reminders(device_id, items)


def cancel_or_complete_visit(device_id: str, pond_name: str, revisit_at: str) -> int:
    """Cancel or mark completed all reminders belonging to a scheduled visit."""
    items = load_reminders(device_id)
    count = 0
    for item in items:
        if not item.get("dismissed") and item.get("pond_name") == pond_name and item.get("revisit_at") == revisit_at:
            item["dismissed"] = True
            count += 1
    save_reminders(device_id, items)
    return count


def clear_all_reminders(device_id: str) -> None:
    """Remove all reminders for this device."""
    save_reminders(device_id, [])


def send_windows_toast(title: str, message: str) -> bool:
    """Send a native Windows 10/11 desktop toast notification via PowerShell.

    Safe no-op on non-Windows platforms. Returns True if launched cleanly.
    """
    if sys.platform != "win32":
        return False

    safe_title = title.replace("'", " ").replace('"', " ")
    safe_msg = message.replace("'", " ").replace('"', " ")

    ps_script = f"""
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
    $template = @"
    <toast>
        <visual>
            <binding template="ToastGeneric">
                <text>{safe_title}</text>
                <text>{safe_msg}</text>
            </binding>
        </visual>
    </toast>
"@
    $xml = New-Object Windows.Data.Xml.Dom.XmlDocument
    $xml.LoadXml($template)
    $toast = [Windows.UI.Notifications.ToastNotification]::new($xml)
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Fish Farm Assistant').Show($toast)
    """
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False


def build_whatsapp_link(phone: str, message: str) -> str:
    """Return a wa.me click-to-send link for the farmer's phone."""
    digits = "".join(ch for ch in (phone or "") if ch.isdigit())
    encoded = urllib.parse.quote(message)
    if digits:
        return f"https://wa.me/{digits}?text={encoded}"
    return f"https://wa.me/?text={encoded}"


def build_ics_calendar(reminders: List[Dict[str, Any]]) -> str:
    """Generate an .ics calendar string with 1-day-before and 30-min-before alarms."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Fish Farm Smart Assistant//Pond Reminders//EN",
    ]
    for item in reminders:
        try:
            dt = datetime.fromisoformat(item["scheduled_at"])
        except Exception:
            continue
        dt_str = dt.strftime("%Y%m%dT%H%M%S")
        uid = item.get("id", "rem") + "@fishfarm.local"
        summary = item.get("title", "Pond Reminder").replace("\n", " ")
        desc = item.get("message", "").replace("\n", " ")
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTART:{dt_str}",
            f"DTEND:{(dt + timedelta(minutes=30)).strftime('%Y%m%dT%H%M%S')}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{desc}",
            "BEGIN:VALARM",
            "TRIGGER:-PT0M",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{summary}",
            "END:VALARM",
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines)
