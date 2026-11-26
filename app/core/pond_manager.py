"""Per-device Pond Registry: create and manage farmer ponds locally.

Stores each pond's ID, fish species, minimum daily feed (kg), and optional notes
in `local_farm_logs/ponds_<device_id>.json`.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
_LOGS_DIR = _REPO_ROOT / "local_farm_logs"
_LOGS_DIR.mkdir(parents=True, exist_ok=True)

FISH_SPECIES_OPTIONS = [
    "Rohu (Labeo rohita)",
    "Catla (Catla catla)",
    "Mrigal",
    "Tilapia",
    "Pangasius (Basa)",
    "Common Carp",
    "Grass Carp",
    "Shrimp / Prawn",
    "Mixed Carp",
    "Other",
]


def _ponds_path(device_id: str) -> Path:
    return _LOGS_DIR / f"ponds_{device_id}.json"


def load_ponds(device_id: str) -> List[Dict[str, Any]]:
    """Load all saved ponds for this device."""
    path = _ponds_path(device_id)
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_ponds(device_id: str, ponds: List[Dict[str, Any]]) -> None:
    """Persist ponds list to device JSON file."""
    path = _ponds_path(device_id)
    path.write_text(json.dumps(ponds, indent=2), encoding="utf-8")


def add_or_update_pond(
    device_id: str,
    pond_id: str,
    fish_species: str,
    min_feed_kg: float,
    area_acres: float = 1.0,
) -> Dict[str, Any]:
    """Create a new pond or update an existing one with the same pond_id."""
    clean_id = pond_id.strip()
    if not clean_id:
        raise ValueError("Pond ID cannot be empty.")

    ponds = load_ponds(device_id)
    record = {
        "pond_id": clean_id,
        "fish_species": fish_species,
        "min_feed_kg": float(min_feed_kg),
        "area_acres": float(area_acres),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

    # Replace if pond_id already exists (case-insensitive)
    updated = [p for p in ponds if p.get("pond_id", "").lower() != clean_id.lower()]
    updated.append(record)
    save_ponds(device_id, updated)
    return record


def get_pond_by_id(device_id: str, pond_id: str) -> Optional[Dict[str, Any]]:
    """Return pond dict matching pond_id, or None."""
    for p in load_ponds(device_id):
        if p.get("pond_id", "").lower() == pond_id.strip().lower():
            return p
    return None


def delete_pond(device_id: str, pond_id: str) -> None:
    """Delete a pond from the device registry."""
    ponds = load_ponds(device_id)
    remaining = [p for p in ponds if p.get("pond_id", "").lower() != pond_id.strip().lower()]
    save_ponds(device_id, remaining)
