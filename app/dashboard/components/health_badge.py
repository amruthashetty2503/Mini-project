"""Color-coded Fish & Water Health Status Component.

Renders an unmistakable visual health meter (Green / Yellow / Red)
after predictions across all dashboard tabs so farmers immediately see
both Water Health and Fish Health at a glance.
"""

from typing import Optional, Dict, Any
import streamlit as st


def evaluate_water_and_fish_health(
    do_mg_l: Optional[float] = None,
    nh3_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    temp_c: Optional[float] = None,
    revisit_days: Optional[int] = None,
    planned_hours: Optional[int] = None,
) -> Dict[str, Any]:
    """Compute intuitive Green / Yellow / Red health tiers for Water and Fish."""
    # Start at healthy (score 90) and deduct for stressors
    water_score = 92
    fish_score = 92
    water_reasons = []
    fish_reasons = []

    if nh3_mg_l is not None:
        if nh3_mg_l >= 0.10:
            water_score -= 60
            fish_score -= 60
            water_reasons.append(f"Critical NH3 ({nh3_mg_l:.3f} mg/L)")
            fish_reasons.append("High ammonia toxicity stress")
        elif nh3_mg_l >= 0.05:
            water_score -= 35
            fish_score -= 30
            water_reasons.append(f"Elevated NH3 ({nh3_mg_l:.3f} mg/L)")
            fish_reasons.append("Reduced appetite from ammonia")
        elif nh3_mg_l >= 0.02:
            water_score -= 15
            fish_score -= 10
            water_reasons.append(f"Mild NH3 ({nh3_mg_l:.3f} mg/L)")

    if do_mg_l is not None:
        if do_mg_l < 2.5:
            water_score -= 55
            fish_score -= 65
            water_reasons.append(f"Critical Low Oxygen ({do_mg_l:.1f} mg/L)")
            fish_reasons.append("Severe suffocation / hypoxia risk")
        elif do_mg_l < 3.5:
            water_score -= 28
            fish_score -= 32
            water_reasons.append(f"Low Morning Oxygen ({do_mg_l:.1f} mg/L)")
            fish_reasons.append("Sluggish swimming & low feeding")
        elif do_mg_l < 4.0:
            water_score -= 12
            fish_score -= 12
            water_reasons.append(f"Moderate Oxygen ({do_mg_l:.1f} mg/L)")

    if ph is not None:
        if ph < 6.5 or ph > 9.0:
            water_score -= 30
            fish_score -= 25
            water_reasons.append(f"Extreme pH ({ph:.2f})")
            fish_reasons.append("Gill irritation from pH")
        elif ph < 6.8 or ph > 8.5:
            water_score -= 12
            fish_score -= 8
            water_reasons.append(f"Slightly off pH ({ph:.2f})")

    if temp_c is not None:
        if temp_c >= 34.0 or temp_c <= 18.0:
            water_score -= 20
            fish_score -= 25
            water_reasons.append(f"Thermal extreme ({temp_c:.1f}°C)")
            fish_reasons.append("Temperature stress")
        elif temp_c >= 32.0:
            water_score -= 10
            fish_score -= 10
            water_reasons.append(f"Warm water ({temp_c:.1f}°C)")

    if planned_hours is not None:
        if planned_hours > 48:
            water_score -= 55
            fish_score -= 65
            water_reasons.append(f"{planned_hours}-hr gap too long without water check")
            fish_reasons.append(f"No feeding/check for {planned_hours} hrs = starvation risk")
        elif planned_hours > 24:
            water_score -= 22
            fish_score -= 28
            water_reasons.append(f"{planned_hours}-hr gap is longer than daily check")
            fish_reasons.append(f"Fish need daily feed within 24 hrs")
    elif revisit_days is not None:
        if revisit_days >= 25:
            water_score -= 55
            fish_score -= 65
            water_reasons.append(f"{revisit_days}-day gap too long without water check")
            fish_reasons.append(f"No feeding/check for {revisit_days} days = starvation/mortality risk")
        elif revisit_days >= 15:
            water_score -= 25
            fish_score -= 30
            water_reasons.append(f"{revisit_days}-day revisit gap is long")
            fish_reasons.append(f"Check feeding & growth earlier than {revisit_days} days")

    water_score = max(5, min(100, water_score))
    fish_score = max(5, min(100, fish_score))

    def _tier(score: int, ok_msg: str, reasons: list) -> Dict[str, Any]:
        if score >= 75:
            return {
                "label": "HEALTHY (GREEN)",
                "emoji": "🟢",
                "color": "#059669",
                "bg": "#ecfdf5",
                "border": "#10b981",
                "bar": "#10b981",
                "score": score,
                "note": ok_msg if not reasons else ", ".join(reasons),
            }
        if score >= 45:
            return {
                "label": "CAUTION (YELLOW)",
                "emoji": "🟡",
                "color": "#b45309",
                "bg": "#fffbeb",
                "border": "#f59e0b",
                "bar": "#f59e0b",
                "score": score,
                "note": ", ".join(reasons) if reasons else "Watch closely",
            }
        return {
            "label": "CRITICAL (RED)",
            "emoji": "🔴",
            "color": "#dc2626",
            "bg": "#fef2f2",
            "border": "#ef4444",
            "bar": "#ef4444",
            "score": score,
            "note": ", ".join(reasons) if reasons else "Immediate action required",
        }

    return {
        "water": _tier(water_score, "Clean, balanced pond water", water_reasons),
        "fish": _tier(fish_score, "Active, healthy & feeding well", fish_reasons),
    }


def render_health_color_meter(
    do_mg_l: Optional[float] = None,
    nh3_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    temp_c: Optional[float] = None,
    revisit_days: Optional[int] = None,
    planned_hours: Optional[int] = None,
    title: str = "🎨 Color Health Status (Water & Fish)",
) -> None:
    """Render side-by-side Green/Yellow/Red health status cards with visual color bars."""
    health = evaluate_water_and_fish_health(
        do_mg_l=do_mg_l, nh3_mg_l=nh3_mg_l, ph=ph, temp_c=temp_c,
        revisit_days=revisit_days, planned_hours=planned_hours,
    )
    w = health["water"]
    f = health["fish"]

    st.markdown(f"#### {title}")
    c1, c2 = st.columns(2)
    with c1:
        st.markdown(
            f"""
            <div style="background-color: {w['bg']}; border: 2px solid {w['border']}; border-radius: 10px; padding: 0.9rem 1.05rem;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-weight: 800; font-size: 1rem; color: {w['color']};">💧 Water Health: {w['emoji']} {w['label']}</span>
                    <span style="font-weight: 800; font-size: 0.95rem; color: {w['color']};">{w['score']}/100</span>
                </div>
                <div style="background-color: #e2e8f0; border-radius: 999px; height: 10px; margin: 0.55rem 0; overflow: hidden;">
                    <div style="background-color: {w['bar']}; width: {w['score']}%; height: 100%; border-radius: 999px;"></div>
                </div>
                <div style="font-size: 0.83rem; color: #1e293b;">{w['note']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            f"""
            <div style="background-color: {f['bg']}; border: 2px solid {f['border']}; border-radius: 10px; padding: 0.9rem 1.05rem;">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <span style="font-weight: 800; font-size: 1rem; color: {f['color']};">🐟 Fish Health: {f['emoji']} {f['label']}</span>
                    <span style="font-weight: 800; font-size: 0.95rem; color: {f['color']};">{f['score']}/100</span>
                </div>
                <div style="background-color: #e2e8f0; border-radius: 999px; height: 10px; margin: 0.55rem 0; overflow: hidden;">
                    <div style="background-color: {f['bar']}; width: {f['score']}%; height: 100%; border-radius: 999px;"></div>
                </div>
                <div style="font-size: 0.83rem; color: #1e293b;">{f['note']}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
