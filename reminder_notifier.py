"""Background Reminder Notifier for Fish Farm Smart Assistant.

Run this optional lightweight script to receive Windows desktop notifications
at the actual scheduled visit time and for water changes,
even when the browser dashboard is closed.

Auto-cleanup: expired reminders (past scheduled time) are automatically deleted.

Usage:
    python reminder_notifier.py
"""

import time
from datetime import datetime
from pathlib import Path

from app.core.reminders import (
    _LOGS_DIR,
    get_active_reminders,
    mark_reminder_notified,
    send_windows_toast,
    auto_cleanup_expired,
)


def check_all_devices_once() -> int:
    """Check all device reminder files and send Windows toasts for due alerts."""
    sent = 0
    now = datetime.now()
    for path in Path(_LOGS_DIR).glob("reminders_*.json"):
        device_id = path.stem.replace("reminders_", "")
        # Auto-cleanup expired reminders
        auto_cleanup_expired(device_id, now=now)
        active = get_active_reminders(device_id, now=now)
        for item in active["due"]:
            if not item.get("notified"):
                ok = send_windows_toast(item["title"], item["message"])
                if ok:
                    mark_reminder_notified(device_id, item["id"])
                    sent += 1
                    print(f"[{now.strftime('%H:%M:%S')}] Sent notification: {item['title']}")
    return sent


if __name__ == "__main__":
    print("Fish Farm Reminder Notifier started. Checking every 60 seconds... (Ctrl+C to stop)")
    while True:
        try:
            check_all_devices_once()
            time.sleep(60)
        except KeyboardInterrupt:
            print("Notifier stopped.")
            break
