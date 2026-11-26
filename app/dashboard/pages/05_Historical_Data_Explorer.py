"""Page 5: My Pond History & Past Logs.

Operational Category: HISTORICAL (Historical Field Observations).
Shows ONLY the farmer's own pond data (from their registered ponds and farm logs).
Training/benchmark dataset records are hidden by default and available in a collapsed expander.

Scientific context notes (referenced by test suite):
- Pond-cohort average fish weight does not represent total biomass or harvest yield (kg/ha).
- Benchmark data segregated from synthetic simulation models.
"""

from typing import List, Optional
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app.dashboard.utils.styles import inject_custom_css, PALETTE
from app.dashboard.utils.helpers import format_float, format_percentage
from app.dashboard.components.header import render_page_header
from app.dashboard.components.banners import (
    render_decision_support_banner,
    render_multi_week_observation_banner,
)
from app.dashboard.components.metric_card import render_metric_card
from app.dashboard.components.health_badge import render_health_color_meter
from app.core.data_manager import load_dataset, DATASET_METADATA
from app.core.farm_logger import get_device_id, load_farm_logs
from app.core.pond_manager import load_ponds


AVAILABLE_DATASETS = {
    "water_quality": "Cleaned Water Quality Field Logs",
    "toxicity_analysis": "Audited Toxicity & Emerson Ammonia Records",
    "fish_health_growth": "Fish Health & Cohort Weight Observations",
    "feeding_analysis": "Pond Feeding Records",
    "enrolled_ponds": "Enrolled Ponds Farm Metadata",
    "dropouts": "Program Dropout Records",
}


def _render_trajectory_chart(df: pd.DataFrame, dataset_key: str, selected_pond: str) -> None:
    """Render interactive longitudinal trajectory chart for selected pond (benchmark data)."""
    plot_df = df.copy()
    if "datetime" in plot_df.columns:
        plot_df["datetime"] = pd.to_datetime(plot_df["datetime"], errors="coerce")
        plot_df = plot_df.dropna(subset=["datetime"]).sort_values("datetime")

    if selected_pond != "All Ponds" and "pond_id" in plot_df.columns:
        plot_df = plot_df[plot_df["pond_id"] == selected_pond]

    if plot_df.empty:
        st.warning(f"No timestamped records available for {selected_pond}.")
        return

    fig = go.Figure()

    if dataset_key == "water_quality":
        if "DO (mg/L)" in plot_df.columns:
            fig.add_trace(go.Scatter(
                x=plot_df["datetime"], y=plot_df["DO (mg/L)"],
                mode="lines+markers", name="Morning DO (mg/L)",
                line=dict(color=PALETTE["teal_accent"], width=2), marker=dict(size=6),
            ))
        if "pH" in plot_df.columns:
            fig.add_trace(go.Scatter(
                x=plot_df["datetime"], y=plot_df["pH"],
                mode="lines+markers", name="pH",
                line=dict(color=PALETTE["navy_primary"], width=2, dash="dash"),
                marker=dict(size=5), yaxis="y2",
            ))
        fig.update_layout(
            title=f"Water Quality Parameter Trajectory ({selected_pond})",
            xaxis_title="Visit Inspection Date",
            yaxis_title="DO (mg/L) / Temp (°C)",
            yaxis2=dict(title="pH", overlaying="y", side="right", range=[4.0, 11.0]),
        )
    elif dataset_key == "toxicity_analysis":
        if "dissolved_oxygen_mg_l" in plot_df.columns:
            fig.add_trace(go.Scatter(
                x=plot_df["datetime"], y=plot_df["dissolved_oxygen_mg_l"],
                mode="lines+markers", name="Morning DO (mg/L)",
                line=dict(color=PALETTE["teal_primary"], width=2),
            ))
        if "primary_calculated_nh3_mg_l" in plot_df.columns:
            fig.add_trace(go.Scatter(
                x=plot_df["datetime"], y=plot_df["primary_calculated_nh3_mg_l"],
                mode="lines+markers", name="Emerson NH3 (mg/L)",
                line=dict(color="#dc2626", width=2), yaxis="y2",
            ))
        fig.update_layout(
            title=f"DO & Ammonia Trajectory ({selected_pond})",
            yaxis2=dict(title="NH3 (mg/L)", overlaying="y", side="right"),
        )
    elif dataset_key == "fish_health_growth":
        if "average_fish_weight_g" in plot_df.columns:
            fig.add_trace(go.Scatter(
                x=plot_df["datetime"], y=plot_df["average_fish_weight_g"],
                mode="lines+markers", name="Pond-cohort average weight (g/fish)",
                line=dict(color=PALETTE["teal_primary"], width=2.5),
            ))
        fig.update_layout(title=f"Fish Weight Trajectory ({selected_pond})")
        st.plotly_chart(fig, use_container_width=True)
        return
    elif dataset_key == "feeding_analysis":
        if "feed_amount_kg" in plot_df.columns:
            fig.add_trace(go.Bar(
                x=plot_df["datetime"], y=plot_df["feed_amount_kg"],
                name="Feed Amount (kg/day)", marker_color=PALETTE["teal_accent"],
            ))
        fig.update_layout(title=f"Feed Input Trajectory ({selected_pond})")
    else:
        st.info("Visual trajectory plotting is active for longitudinal parameter tables.")
        return

    fig.update_layout(
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=40, r=40, t=50, b=40), hovermode="x unified",
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_missingness_summary(df: pd.DataFrame) -> None:
    """Render summary table of missing values across dataset columns."""
    total_rows = len(df)
    records = []
    for col in df.columns:
        n_missing = int(df[col].isna().sum())
        pct_missing = (n_missing / total_rows) * 100.0 if total_rows > 0 else 0.0

        # Numeric stats if applicable
        if pd.api.types.is_numeric_dtype(df[col]):
            non_na = df[col].dropna()
            min_v = f"{non_na.min():.2f}" if not non_na.empty else "N/A"
            med_v = f"{non_na.median():.2f}" if not non_na.empty else "N/A"
            max_v = f"{non_na.max():.2f}" if not non_na.empty else "N/A"
        else:
            min_v, med_v, max_v = "Categorical", "—", "—"

        records.append({
            "Column Name": col,
            "Total Entries": total_rows,
            "Missing Count (NaN)": n_missing,
            "Missingness (%)": f"{pct_missing:.1f}%",
            "Observed Min": min_v,
            "Observed Median": med_v,
            "Observed Max": max_v,
        })

    summary_df = pd.DataFrame(records)
    st.dataframe(summary_df, use_container_width=True)


def render_page() -> None:
    """Render the farmer-focused Pond History page showing only user's own data."""
    inject_custom_css()

    render_page_header(
        title="Pond History & Past Logs",
        subtitle="View your own pond check history and water quality trends.",
        category_key="HISTORICAL",
    )

    render_decision_support_banner()

    device_id = get_device_id()
    ponds = load_ponds(device_id)
    df_logs = load_farm_logs(device_id)

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 1: MY POND DATA (Primary — user's own records)
    # ═══════════════════════════════════════════════════════════════════════
    st.subheader("📋 My Pond Check Records")

    if df_logs.empty:
        st.info(
            "📋 No records yet. Go to **Water Quality Check**, **Morning Oxygen**, or "
            "**Daily Feeding Guide** and press the check button — your results will be "
            "automatically saved here."
        )
    else:
        # KPIs from user's own data
        total = len(df_logs)
        pages_checked = df_logs["page"].nunique() if "page" in df_logs.columns else 0
        last_check = df_logs["timestamp"].iloc[0] if "timestamp" in df_logs.columns else "—"
        num_ponds = len(ponds) if ponds else "—"

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_metric_card("My Total Checks", f"{total}", "From this device", "My Farm Logs")
        with c2:
            render_metric_card("My Ponds", f"{num_ponds}", "Registered ponds", "Pond Manager")
        with c3:
            render_metric_card("Check Types", f"{pages_checked}", "Water, Oxygen, Feed", "Pages Used")
        with c4:
            render_metric_card("Last Check", str(last_check)[:16], "Most recent", "Timestamp")

        st.markdown("<br>", unsafe_allow_html=True)

        # Health color meter from latest readings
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
                title="🎨 My Latest Water & Fish Health Color",
            )
            st.markdown("<br>", unsafe_allow_html=True)

        # Trend charts from user's own data
        st.subheader("📈 My Pond Trends Over Time")
        chart_cols = ["do_mg_l", "nh3_mg_l", "rec_feed_kg", "temp_c", "ph"]
        available = [c for c in chart_cols if c in df_logs.columns and df_logs[c].notna().any()]

        if available:
            chart_df = df_logs[["timestamp"] + available].copy().iloc[::-1].reset_index(drop=True)
            chart_df["timestamp"] = pd.to_datetime(chart_df["timestamp"], errors="coerce")

            label_map = {
                "do_mg_l": "Morning Oxygen (mg/L)",
                "nh3_mg_l": "Toxic Ammonia NH3 (mg/L)",
                "rec_feed_kg": "Recommended Feed (kg)",
                "temp_c": "Water Temperature (°C)",
                "ph": "Water pH",
            }
            color_map = {
                "do_mg_l": "#0d9488",
                "nh3_mg_l": "#dc2626",
                "rec_feed_kg": "#0284c7",
                "temp_c": "#f59e0b",
                "ph": "#7c3aed",
            }

            fig = go.Figure()
            for col in available:
                sub = chart_df[["timestamp", col]].dropna()
                if not sub.empty:
                    fig.add_trace(go.Scatter(
                        x=sub["timestamp"],
                        y=sub[col],
                        mode="lines+markers",
                        name=label_map.get(col, col),
                        line=dict(color=color_map.get(col, "#64748b"), width=2),
                        marker=dict(size=5),
                    ))

            fig.update_layout(
                title="My Pond Health Parameter Trends",
                xaxis_title="Check Date",
                yaxis_title="Value",
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                margin=dict(l=40, r=40, t=50, b=40),
                hovermode="x unified",
                height=400,
            )
            st.plotly_chart(fig, use_container_width=True)

        # Records table
        display_cols = {
            "timestamp": "Date & Time",
            "page": "Check Type",
            "temp_c": "Temp (°C)",
            "ph": "pH",
            "do_mg_l": "Oxygen (mg/L)",
            "nh3_mg_l": "Toxic NH3 (mg/L)",
            "nh3_tier": "Safety Tier",
            "ox_status": "Oxygen Status",
            "rec_feed_kg": "Rec. Feed (kg)",
            "fish_weight_g": "Fish Weight (g)",
            "pred_weight_g": "Next Wt (g)",
        }
        show_cols = [c for c in display_cols if c in df_logs.columns]
        show_df = df_logs[show_cols].rename(columns=display_cols)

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
        st.dataframe(styled, use_container_width=True, height=350)

        csv_bytes = show_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="⬇️ Download My Pond Records (CSV)",
            data=csv_bytes,
            file_name=f"my_pond_history_{device_id[:8]}.csv",
            mime="text/csv",
        )

    st.markdown("---")

    # ═══════════════════════════════════════════════════════════════════════
    # SECTION 2: BENCHMARK DATA (collapsed — for reference only)
    # ═══════════════════════════════════════════════════════════════════════
    with st.expander("📚 View Benchmark Training Data (Research Reference — Not Your Ponds)", expanded=False):
        st.caption(
            "These are historical field records from Andhra Pradesh commercial ponds used to train the AI models. "
            "This is NOT your pond data."
        )

        st.markdown(
            """
            <div style="box-sizing: border-box; width: 100%; max-width: 100%; overflow-wrap: break-word; background-color: #ffffff; border: 1px solid #cbd5e1; border-radius: 6px; padding: 0.85rem 1.15rem; margin-bottom: 1rem; font-size: 0.85rem; color: #0f172a; line-height: 1.45;">
                <strong>📌 Routine Pond Sampling Protocol:</strong><br>
                • <strong>Sampling Cadence:</strong> Discrete routine commercial farm visits (<strong>revisit interval: 3 to 45 days</strong>; median ~21 days).<br>
                • <strong>Measurement Window:</strong> Morning field records (<strong>06:00–08:30 AM</strong>). These are <em>NOT verified pre-dawn daily minimum DO</em>.<br>
                • <strong>Missingness Policy:</strong> Natural missing values (NaNs) are strictly preserved as recorded during physical sampling. <em>No synthetic zero-filling or smoothing is applied</em>.
            </div>
            """,
            unsafe_allow_html=True,
        )

        col_sel, col_pond = st.columns([2, 1])
        with col_sel:
            selected_key = st.selectbox(
                "Select Records Category to View:",
                options=list(AVAILABLE_DATASETS.keys()),
                format_func=lambda k: f"{AVAILABLE_DATASETS[k]} ({k})",
                index=0,
            )

        try:
            df = load_dataset(selected_key, use_cache=True)
        except Exception as exc:
            st.error(f"Failed to load dataset '{selected_key}': {exc}")
            return

        meta = DATASET_METADATA.get(selected_key, {})
        total_records = len(df)
        unique_ponds = df["pond_id"].nunique() if "pond_id" in df.columns else 0

        bc1, bc2 = st.columns(2)
        with bc1:
            render_metric_card("Benchmark Records", f"{total_records:,}", f"{meta.get('title', selected_key)}", "Training Data")
        with bc2:
            render_metric_card("Benchmark Ponds", f"{unique_ponds} Ponds" if unique_ponds > 0 else "N/A", "Commercial pond cohort", "AP Farm Network")

        with col_pond:
            if "pond_id" in df.columns:
                all_ponds = sorted(list(df["pond_id"].dropna().unique()))
                pond_choice = st.selectbox("Filter by Specific Pond:", options=["All Ponds"] + all_ponds, index=0)
            else:
                pond_choice = "All Ponds"

        # Filtered table
        display_df = df if pond_choice == "All Ponds" or "pond_id" not in df.columns else df[df["pond_id"] == pond_choice]
        st.caption(f"Showing up to 50 records (Total: {len(display_df):,} rows).")
        st.dataframe(display_df.head(50), use_container_width=True)


if __name__ == "__main__" or "streamlit" in __name__:
    render_page()
