"""Farm Logger: Per-device local data store for farmer-submitted pond check records.

Each device gets a unique UUID. All form submissions are stored locally as a CSV
so the farmer can see their own history and predictions use their local data first.
"""

import csv
import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

import pandas as pd
import streamlit as st

# Root of the logs folder (sits next to dashboard.py)
_REPO_ROOT = Path(__file__).resolve().parents[2]
_LOGS_DIR = _REPO_ROOT / "local_farm_logs"
_DEVICE_ID_FILE = _REPO_ROOT / ".farm_device_id"
_SQLITE_DB_PATH = _LOGS_DIR / "farm_data.db"

_LOGS_DIR.mkdir(parents=True, exist_ok=True)


def _ensure_sqlite_table() -> None:
    """Ensure local SQLite table exists for storing pond readings."""
    with sqlite3.connect(_SQLITE_DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS farm_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT,
                device_id TEXT,
                page TEXT,
                temp_c REAL,
                ph REAL,
                do_mg_l REAL,
                tan_mg_l REAL,
                fish_weight_g REAL,
                feed_kg REAL,
                revisit_days INTEGER,
                nh3_mg_l REAL,
                nh3_tier TEXT,
                ox_status TEXT,
                rec_feed_kg REAL,
                pred_weight_g REAL,
                extra_json TEXT
            )
            """
        )
        conn.commit()

# CSV column order
_COLUMNS = [
    "timestamp", "device_id", "page", "temp_c", "ph", "do_mg_l",
    "tan_mg_l", "fish_weight_g", "feed_kg", "revisit_days",
    "nh3_mg_l", "nh3_tier", "ox_status", "rec_feed_kg", "pred_weight_g",
    "extra_json",
]


def get_device_id() -> str:
    """Return (or create and persist) a stable device-level UUID.

    Priority:
      1. st.session_state (fastest; survives page navigations in one session)
      2. .farm_device_id file on disk (survives app restarts)
      3. Fresh UUID written to both
    """
    if "farm_device_id" in st.session_state:
        return st.session_state["farm_device_id"]

    if _DEVICE_ID_FILE.exists():
        device_id = _DEVICE_ID_FILE.read_text(encoding="utf-8").strip()
    else:
        device_id = str(uuid.uuid4())
        _DEVICE_ID_FILE.write_text(device_id, encoding="utf-8")

    st.session_state["farm_device_id"] = device_id
    return device_id


def _log_path(device_id: str) -> Path:
    return _LOGS_DIR / f"farm_log_{device_id}.csv"


def log_farm_entry(
    device_id: str,
    page: str,
    inputs: Dict[str, Any],
    results: Dict[str, Any],
) -> None:
    """Append one row to the device-specific CSV log.

    Parameters
    ----------
    device_id : str
        Device UUID from get_device_id().
    page : str
        Short page label, e.g. "water_quality", "do_oxygen", "feeding".
    inputs : dict
        Raw numeric inputs: temp_c, ph, do_mg_l, tan_mg_l, fish_weight_g,
        feed_kg, revisit_days (all optional; missing ones default to None).
    results : dict
        Computed results: nh3_mg_l, nh3_tier, ox_status, rec_feed_kg,
        pred_weight_g, and anything else (goes into extra_json).
    """
    path = _log_path(device_id)
    write_header = not path.exists()

    known_result_keys = {"nh3_mg_l", "nh3_tier", "ox_status", "rec_feed_kg", "pred_weight_g"}
    extra = {k: v for k, v in results.items() if k not in known_result_keys}

    row = {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "device_id": device_id,
        "page": page,
        "temp_c": inputs.get("temp_c"),
        "ph": inputs.get("ph"),
        "do_mg_l": inputs.get("do_mg_l"),
        "tan_mg_l": inputs.get("tan_mg_l"),
        "fish_weight_g": inputs.get("fish_weight_g"),
        "feed_kg": inputs.get("feed_kg"),
        "revisit_days": inputs.get("revisit_days"),
        "nh3_mg_l": results.get("nh3_mg_l"),
        "nh3_tier": results.get("nh3_tier"),
        "ox_status": results.get("ox_status"),
        "rec_feed_kg": results.get("rec_feed_kg"),
        "pred_weight_g": results.get("pred_weight_g"),
        "extra_json": json.dumps(extra) if extra else "",
    }

    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=_COLUMNS)
        if write_header:
            writer.writeheader()
        writer.writerow(row)

    # Also persist into local SQLite database
    try:
        _ensure_sqlite_table()
        with sqlite3.connect(_SQLITE_DB_PATH) as conn:
            conn.execute(
                """
                INSERT INTO farm_logs (
                    timestamp, device_id, page, temp_c, ph, do_mg_l,
                    tan_mg_l, fish_weight_g, feed_kg, revisit_days,
                    nh3_mg_l, nh3_tier, ox_status, rec_feed_kg, pred_weight_g, extra_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [row[c] for c in _COLUMNS],
            )
            conn.commit()
    except Exception:
        pass


def load_farm_logs(device_id: str) -> pd.DataFrame:
    """Return all logged entries for this device as a DataFrame (newest first)."""
    path = _log_path(device_id)
    if not path.exists():
        return pd.DataFrame(columns=_COLUMNS)
    df = pd.read_csv(path, dtype=str)
    # Convert numeric columns
    num_cols = ["temp_c", "ph", "do_mg_l", "tan_mg_l", "fish_weight_g",
                "feed_kg", "revisit_days", "nh3_mg_l", "rec_feed_kg", "pred_weight_g"]
    for col in num_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    # Newest first
    df = df.iloc[::-1].reset_index(drop=True)
    return df


def get_local_training_data(
    device_id: str,
    feature_col: str,
    target_col: str,
    min_rows: int = 10,
) -> Optional[Tuple[pd.Series, pd.Series]]:
    """Return (X, y) for a simple local linear model, or None if too few rows.

    Parameters
    ----------
    feature_col : str  Column name for X (e.g. "do_mg_l")
    target_col  : str  Column name for y (e.g. "rec_feed_kg")
    min_rows    : int  Minimum rows required (default 10)
    """
    df = load_farm_logs(device_id)
    subset = df[[feature_col, target_col]].dropna()
    if len(subset) < min_rows:
        return None
    return subset[feature_col], subset[target_col]


def blend_local_global(local_pred: float, global_pred: float, local_weight: float = 0.70) -> float:
    """Weighted blend: 70 % local data, 30 % global model (by default)."""
    return local_weight * local_pred + (1.0 - local_weight) * global_pred
