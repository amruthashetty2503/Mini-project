"""Header component for dashboard pages."""

import streamlit as st
from app.dashboard.utils.helpers import CATEGORIES


def render_page_header(
    title: str,
    subtitle: str,
    category_key: str,
) -> None:
    """Render consistent branded header banner with category badge."""
    cat_info = CATEGORIES.get(category_key, {
        "label": category_key,
        "description": "",
        "badge_class": "category-benchmark",
    })

    badge_html = (
        f'<span class="category-badge {cat_info["badge_class"]}">'
        f'{cat_info["label"]}'
        f'</span>'
    )

    header_html = f"""<div class="aquaculture-header" style="box-sizing: border-box; width: 100%; max-width: 100%; overflow: visible; background: linear-gradient(135deg, #0c2340 0%, #0d5c75 100%); color: #ffffff !important; padding: 1.15rem 1.6rem; border-radius: 8px; margin-bottom: 1rem; box-shadow: 0 2px 4px rgba(0, 0, 0, 0.08);">
<h1 class="hero-title" style="color: #ffffff !important; -webkit-text-fill-color: #ffffff !important; margin: 0; font-size: 1.7rem; font-weight: 800; letter-spacing: -0.02em; line-height: 1.25; text-shadow: 0 1px 2px rgba(0, 0, 0, 0.35); overflow-wrap: break-word; word-wrap: break-word; word-break: break-word;"><span style="color: #ffffff !important; -webkit-text-fill-color: #ffffff !important;">{title}</span></h1>
<p class="hero-subtitle" style="color: #f8fafc !important; -webkit-text-fill-color: #f8fafc !important; font-size: 0.92rem; margin: 0.35rem 0 0 0; font-weight: 400; line-height: 1.4; overflow-wrap: break-word; word-wrap: break-word;"><span style="color: #f8fafc !important; -webkit-text-fill-color: #f8fafc !important;">{subtitle}</span></p>
<div style="margin-top: 0.65rem; display: flex; align-items: center; flex-wrap: wrap; gap: 0.65rem;">
{badge_html}
<span style="font-size: 0.82rem; color: #ffffff !important; -webkit-text-fill-color: #ffffff !important; font-weight: 500; text-shadow: 0 1px 2px rgba(0, 0, 0, 0.5); overflow-wrap: break-word; word-wrap: break-word;">{cat_info['description']}</span>
</div>
</div>"""
    st.markdown(header_html, unsafe_allow_html=True)

