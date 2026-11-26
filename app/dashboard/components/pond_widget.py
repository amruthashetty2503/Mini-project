"""Reusable Active Pond Selector widget for all operational tabs."""

from typing import Optional, Dict, Any
import streamlit as st

from app.core.farm_logger import get_device_id
from app.core.pond_manager import get_pond_by_id, load_ponds


def render_pond_selector_and_creator(key_prefix: str = "tab") -> Optional[Dict[str, Any]]:
    """Render the Active Pond selector dropdown (create new ponds in My Farm Logs)."""
    device_id = get_device_id()
    saved_ponds = load_ponds(device_id)

    selected_pond_info = None
    if saved_ponds:
        pond_names = [p["pond_id"] for p in saved_ponds]
        default_name = st.session_state.get("active_selected_pond", pond_names[0])
        idx = pond_names.index(default_name) if default_name in pond_names else 0
        chosen_pond = st.selectbox(
            "📍 Active Pond:",
            options=pond_names,
            index=idx,
            key=f"{key_prefix}_pond_picker",
        )
        st.session_state["active_selected_pond"] = chosen_pond
        selected_pond_info = get_pond_by_id(device_id, chosen_pond)
        if selected_pond_info:
            st.caption(
                f"🐟 **{selected_pond_info['pond_id']}** — Fish: **{selected_pond_info['fish_species']}** | "
                f"Min Feed Needed: **{selected_pond_info['min_feed_kg']:.1f} kg/day**"
            )
    else:
        st.caption("💡 Tip: You can create ponds (e.g. Pond 1, Pond 2) in the **My Farm Logs** tab.")

    return selected_pond_info
