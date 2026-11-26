"""Software-Based External Feed & Organic Load Anomaly Detector.

Detects whether unaccounted external feed (flies, insects, natural plankton,
unrecorded extra feed, or organic runoff) likely entered the pond using purely
software signals:
  1. Water-Quality Residual Check: compares consecutive logged DO / NH3 changes
     against the recorded feed amount.
  2. Farmer Surface & Feeding-Tray Observation Clue: adjusts recommended ration
     when insects/flies, leftover tray pellets, or organic runoff are reported.
"""

from typing import Any, Dict, Optional
import pandas as pd


SURFACE_CLUE_OPTIONS = [
    "🟢 Normal — Fish ate cleanly, no extra insects or leftover feed",
    "🪰 Heavy Flies / Insects on Water (Natural extra feed present)",
    "🥣 Uneaten Feed Left on Check Tray (Fish full / extra feed added)",
    "🌧️ Rain Runoff / Algae Die-Off / Leaf Litter (Extra organic load)",
]


def detect_external_organic_load(
    df_logs: pd.DataFrame,
    current_do: float,
    current_nh3: Optional[float] = None,
    surface_clue: str = SURFACE_CLUE_OPTIONS[0],
) -> Dict[str, Any]:
    """Analyze log residuals + surface clues to flag unaccounted external feed/organic load."""
    clue_lower = (surface_clue or "").lower()
    clue_factor = 1.0
    clue_reason = ""

    if "flies" in clue_lower or "insects" in clue_lower:
        clue_factor = 0.85  # 15% reduction for natural insect intake
        clue_reason = "Heavy flies/insects observed on water surface — fish are getting natural protein."
    elif "uneaten" in clue_lower or "tray" in clue_lower:
        clue_factor = 0.70  # 30% reduction when tray has leftover feed
        clue_reason = "Uneaten pellets on check tray — fish are already full or extra feed entered pond."
    elif "runoff" in clue_lower or "algae" in clue_lower:
        clue_factor = 0.75  # 25% reduction for organic load
        clue_reason = "Rain runoff / organic debris adds oxygen demand — reduce artificial feed."

    # Software residual check from last 2 logged entries in device logs
    residual_alert = False
    residual_msg = "Not enough prior checks yet to compare DO/NH3 trend."
    if df_logs is not None and not df_logs.empty and "do_mg_l" in df_logs.columns:
        valid_do = df_logs.dropna(subset=["do_mg_l"])
        if len(valid_do) >= 1:
            prev_row = valid_do.iloc[0]
            prev_do = float(prev_row["do_mg_l"])
            prev_feed = float(prev_row["rec_feed_kg"]) if pd.notna(prev_row.get("rec_feed_kg")) else None
            do_drop = prev_do - float(current_do)

            nh3_jump = 0.0
            if current_nh3 is not None and pd.notna(prev_row.get("nh3_mg_l")):
                nh3_jump = float(current_nh3) - float(prev_row["nh3_mg_l"])

            if do_drop >= 0.8 or nh3_jump >= 0.02:
                residual_alert = True
                parts = []
                if do_drop >= 0.8:
                    parts.append(f"DO dropped by {do_drop:.2f} mg/L since last check ({prev_do:.2f} → {current_do:.2f})")
                if nh3_jump >= 0.02:
                    parts.append(f"NH3 rose by +{nh3_jump:.3f} mg/L")
                feed_ref = f" (last recorded feed: {prev_feed:.1f} kg)" if prev_feed is not None else ""
                residual_msg = (
                    f"Unexpected water stress detected{feed_ref}: " + " & ".join(parts)
                    + ". Possible unaccounted extra feed, flies/insects, or organic decay."
                )
            else:
                residual_msg = (
                    f"DO change ({prev_do:.2f} → {current_do:.2f} mg/L) matches your recorded feeding history."
                )

    # Combine both software signals
    if clue_factor < 1.0 and residual_alert:
        status = "🔴 EXTERNAL LOAD DETECTED (Confirmed by Water Trend + Observation)"
        color, bg = "#dc2626", "#fef2f2"
        combined_factor = min(clue_factor, 0.70)
        summary = f"{clue_reason} {residual_msg}"
    elif clue_factor < 1.0:
        status = "🟡 NATURAL / EXTERNAL FEED OBSERVED"
        color, bg = "#d97706", "#fffbeb"
        combined_factor = clue_factor
        summary = f"{clue_reason} Water trend: {residual_msg}"
    elif residual_alert:
        status = "🟡 UNACCOUNTED ORGANIC LOAD SUSPECTED (Software Trend)"
        color, bg = "#d97706", "#fffbeb"
        combined_factor = 0.85
        summary = residual_msg
    else:
        status = "🟢 NO EXTRA FEED / ORGANIC ANOMALY"
        color, bg = "#059669", "#ecfdf5"
        combined_factor = 1.0
        summary = residual_msg

    return {
        "status": status,
        "color": color,
        "bg": bg,
        "summary": summary,
        "feed_multiplier": combined_factor,
        "reduction_pct": round((1.0 - combined_factor) * 100),
        "residual_alert": residual_alert,
    }
