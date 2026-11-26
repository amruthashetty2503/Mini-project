"""Explainable AI (XAI) Multi-Factor Risk Breakdown Component.

Provides transparent, multi-factor risk attribution (e.g., percentage contribution
of Ammonia, Dissolved Oxygen, pH, Temperature, and Feeding/Revisit load)
matching the Mini Project Synopsis Objective 3.
"""

from typing import Optional, Dict, List, Tuple
import plotly.graph_objects as go
import streamlit as st


def compute_xai_factor_contributions(
    do_mg_l: Optional[float] = None,
    nh3_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    temp_c: Optional[float] = None,
    planned_hours: Optional[int] = None,
) -> Tuple[int, List[Dict[str, object]]]:
    """Compute overall risk % (0-100) and per-factor % attribution."""
    raw_weights: List[Tuple[str, float, str]] = []

    if nh3_mg_l is not None:
        if nh3_mg_l >= 0.10:
            raw_weights.append(("Toxic Ammonia (NH3)", 50.0, f"Critical NH3 ({nh3_mg_l:.4f} mg/L)"))
        elif nh3_mg_l >= 0.05:
            raw_weights.append(("Toxic Ammonia (NH3)", 32.0, f"Elevated NH3 ({nh3_mg_l:.4f} mg/L)"))
        elif nh3_mg_l >= 0.02:
            raw_weights.append(("Toxic Ammonia (NH3)", 15.0, f"Mild NH3 ({nh3_mg_l:.4f} mg/L)"))
        else:
            raw_weights.append(("Toxic Ammonia (NH3)", 4.0, f"Safe NH3 ({nh3_mg_l:.4f} mg/L)"))

    if do_mg_l is not None:
        if do_mg_l < 2.5:
            raw_weights.append(("Dissolved Oxygen (DO)", 55.0, f"Severe hypoxia ({do_mg_l:.2f} mg/L)"))
        elif do_mg_l < 3.5:
            raw_weights.append(("Dissolved Oxygen (DO)", 30.0, f"Low morning DO ({do_mg_l:.2f} mg/L)"))
        elif do_mg_l < 4.0:
            raw_weights.append(("Dissolved Oxygen (DO)", 14.0, f"Moderate DO ({do_mg_l:.2f} mg/L)"))
        else:
            raw_weights.append(("Dissolved Oxygen (DO)", 4.0, f"Healthy DO ({do_mg_l:.2f} mg/L)"))

    if ph is not None:
        if ph < 6.5 or ph > 9.0:
            raw_weights.append(("Water Acidity (pH)", 28.0, f"Extreme pH ({ph:.2f})"))
        elif ph < 6.8 or ph > 8.5:
            raw_weights.append(("Water Acidity (pH)", 14.0, f"Suboptimal pH ({ph:.2f})"))
        else:
            raw_weights.append(("Water Acidity (pH)", 3.0, f"Balanced pH ({ph:.2f})"))

    if temp_c is not None:
        if temp_c >= 34.0 or temp_c <= 18.0:
            raw_weights.append(("Water Temperature", 25.0, f"Thermal stress ({temp_c:.1f} °C)"))
        elif temp_c >= 31.5:
            raw_weights.append(("Water Temperature", 12.0, f"Warm water ({temp_c:.1f} °C)"))
        else:
            raw_weights.append(("Water Temperature", 3.0, f"Optimal temp ({temp_c:.1f} °C)"))

    if planned_hours is not None:
        if planned_hours > 48:
            raw_weights.append(("Revisit / Feed Gap", 40.0, f"Long {planned_hours}-hr gap"))
        elif planned_hours > 24:
            raw_weights.append(("Revisit / Feed Gap", 18.0, f"{planned_hours}-hr gap (>24 hrs)"))
        else:
            raw_weights.append(("Revisit / Feed Gap", 3.0, f"Timely ({planned_hours} hrs)"))

    if not raw_weights:
        return 10, []

    total_raw = sum(w for _, w, _ in raw_weights)
    # Overall risk score capped 5-98%
    overall_risk = int(max(5, min(98, round(total_raw * 0.85))))

    factors = []
    for name, w, desc in raw_weights:
        share_pct = round((w / total_raw) * 100.0, 1) if total_raw > 0 else 0.0
        factors.append({"factor": name, "share_pct": share_pct, "weight": w, "detail": desc})

    factors.sort(key=lambda x: x["share_pct"], reverse=True)
    return overall_risk, factors


def render_xai_risk_breakdown(
    do_mg_l: Optional[float] = None,
    nh3_mg_l: Optional[float] = None,
    ph: Optional[float] = None,
    temp_c: Optional[float] = None,
    planned_hours: Optional[int] = None,
) -> None:
    """Render an Explainable AI (XAI) risk factor breakdown chart and summary."""
    overall_risk, factors = compute_xai_factor_contributions(
        do_mg_l=do_mg_l, nh3_mg_l=nh3_mg_l, ph=ph, temp_c=temp_c, planned_hours=planned_hours
    )
    if not factors:
        return

    top = factors[0]
    second = factors[1] if len(factors) > 1 else None
    summary_text = f"**{overall_risk}% overall risk** — top driver: **{top['detail']}** ({top['share_pct']:.0f}% share)"
    if second:
        summary_text += f", followed by **{second['detail']}** ({second['share_pct']:.0f}% share)."

    with st.expander("🧠 Explainable AI (XAI): Why This Prediction? (Multi-Factor Risk Breakdown)", expanded=False):
        st.info(summary_text)
        fig = go.Figure(
            data=[
                go.Bar(
                    x=[f["share_pct"] for f in factors][::-1],
                    y=[f["factor"] for f in factors][::-1],
                    orientation="h",
                    marker_color="#0d5c75",
                    text=[f"{f['share_pct']:.0f}% ({f['detail']})" for f in factors][::-1],
                    textposition="auto",
                )
            ]
        )
        fig.update_layout(
            title="XAI Multi-Factor Risk Attribution (%)",
            xaxis_title="Contribution to Risk (%)",
            xaxis_range=[0, 105],
            template="plotly_white",
            height=240,
            margin=dict(l=20, r=20, t=40, b=30),
        )
        st.plotly_chart(fig, use_container_width=True)
