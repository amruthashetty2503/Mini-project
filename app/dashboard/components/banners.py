"""Reusable farmer advisory and guidance banners."""

import streamlit as st


def render_decision_support_banner() -> None:
    """Render friendly farmer advisory banner."""
    html = """
    <div style="box-sizing: border-box; width: 100%; max-width: 100%; background: #f0fdf4; border: 1px solid #bbf7d0; border-radius: 8px; padding: 0.65rem 1rem; margin-bottom: 0.85rem; font-size: 0.85rem; color: #166534; line-height: 1.45;">
        <strong>👨‍🌾 Decision-Support Guide for Farmers:</strong>
        This tool gives recommendations to help you care for your ponds. It provides observational analytics and decision-support guidance for qualified farm managers. Always check your pond water before operating aerators or adding feed. Executes <strong>zero automated control commands</strong> (<code>is_automatic_control = False</code>).
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def render_simulation_warning_banner() -> None:
    """Render high-visibility warning banner for simulated scenarios."""
    html = """
    <div style="box-sizing: border-box; width: 100%; max-width: 100%; background: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 0.65rem 1rem; margin-bottom: 0.85rem; font-size: 0.85rem; color: #92400e; line-height: 1.45;">
        <strong>⚠️ SIMULATED SCENARIO ONLY (DEMONSTRATION):</strong>
        Outputs in this section use test benchmark numbers for what-if practice. Operational application to live commercial fish ponds is strictly PROHIBITED (<code>operational_use_permitted = False</code>).
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


def render_multi_week_observation_banner() -> None:
    """Render routine morning check guidance banner."""
    html = """
    <div style="box-sizing: border-box; width: 100%; max-width: 100%; background: #f0f9ff; border: 1px solid #bae6fd; border-radius: 8px; padding: 0.65rem 1rem; margin-bottom: 0.85rem; font-size: 0.85rem; color: #0369a1; line-height: 1.45;">
        <strong>🌅 Morning Routine Pond Check:</strong>
        Guidance is based on routine pond visits (every 3–45 days) and <strong>morning DO observations (06:00–08:30 AM)</strong>.
        These are <em>NOT verified pre-dawn daily minimum DO</em> and NOT live continuous real-time streaming data.
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


