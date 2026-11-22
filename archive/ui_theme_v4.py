"""
UI Theme & Minimalist Dark Terminal Components for Quant Dashboard v4.
Pure presentation layer — zero strategy or data mutation.
"""

from __future__ import annotations

import html
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import streamlit.components.v1 as components

# =============================================================================
# DESIGN TOKENS (Minimalist Low-Glare Dark Palette)
# =============================================================================
PALETTE = {
    "bg_canvas": "#0B0F17",
    "bg_surface": "#111827",
    "bg_elevated": "#151D2A",
    "bg_sidebar": "#0D121B",
    "border_subtle": "#1E293B",
    "border_strong": "#334155",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "emerald": "#34D399",
    "emerald_soft": "rgba(52, 211, 153, 0.12)",
    "crimson": "#F87171",
    "crimson_soft": "rgba(248, 113, 113, 0.12)",
    "amber": "#FBBF24",
    "amber_soft": "rgba(251, 191, 36, 0.12)",
    "sky": "#60A5FA",
    "sky_soft": "rgba(96, 165, 250, 0.12)",
    "orange": "#FB923C",
    "violet": "#A78BFA",
    "violet_soft": "rgba(167, 139, 250, 0.10)",
    "grid": "rgba(148, 163, 184, 0.06)",
}


# =============================================================================
# GLOBAL CSS INJECTION
# =============================================================================
def inject_terminal_css() -> None:
    """Injects minimalist, clean, low-glare dark mode CSS & typography."""
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fira+Code:wght@400;500;600&family=Fira+Sans:wght@400;500;600;700&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {
    --ut-bg: #0B0F17;
    --ut-surface: #111827;
    --ut-elevated: #151D2A;
    --ut-sidebar: #0D121B;
    --ut-border: #1E293B;
    --ut-border-hover: #334155;
    --ut-text: #F1F5F9;
    --ut-muted: #94A3B8;
    --ut-dim: #64748B;
    --ut-emerald: #34D399;
    --ut-emerald-bg: rgba(52, 211, 153, 0.12);
    --ut-crimson: #F87171;
    --ut-crimson-bg: rgba(248, 113, 113, 0.12);
    --ut-amber: #FBBF24;
    --ut-amber-bg: rgba(251, 191, 36, 0.12);
    --ut-sky: #60A5FA;
    --ut-sky-bg: rgba(96, 165, 250, 0.12);

    /* Backward compatibility aliases */
    --tv-bg: #0B0F17;
    --tv-surface: #111827;
    --tv-elevated: #151D2A;
    --tv-sidebar: #0D121B;
    --tv-border: #1E293B;
    --tv-text: #F1F5F9;
    --tv-muted: #94A3B8;
    --tv-emerald: #34D399;
    --tv-crimson: #F87171;
    --tv-sky: #60A5FA;
    --tv-amber: #FBBF24;
}

html {
    scroll-behavior: smooth;
}

html, body, [class*="css"] {
    font-family: 'Inter', 'Fira Sans', system-ui, -apple-system, sans-serif;
    color: var(--ut-text);
}

.stApp {
    background-color: var(--ut-bg);
    color: var(--ut-text);
}

/* Generous minimalist negative space & clean container */
.block-container {
    padding-top: 1.25rem !important;
    padding-bottom: 3rem !important;
    padding-left: 2.25rem !important;
    padding-right: 2.25rem !important;
    max-width: 1440px !important;
}

/* Minimalist top Streamlit header */
header[data-testid="stHeader"] {
    background: rgba(11, 15, 23, 0.82) !important;
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--ut-border);
}

h1, h2, h3, h4 {
    color: var(--ut-text) !important;
    font-weight: 600 !important;
    letter-spacing: -0.02em;
}

/* Sidebar styling */
[data-testid="stSidebar"],
[data-testid="stSidebar"] > div:first-child,
[data-testid="stSidebarContent"] {
    background-color: var(--ut-sidebar) !important;
    border-right: 1px solid var(--ut-border);
}

[data-testid="stSidebar"] .block-container,
[data-testid="stSidebarUserContent"] {
    padding-top: 1.25rem !important;
}

[data-testid="stSidebar"] label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: var(--ut-text) !important;
}

[data-testid="stSidebar"] input {
    color: var(--ut-text) !important;
    background-color: var(--ut-surface) !important;
    border: 1px solid var(--ut-border) !important;
    border-radius: 8px !important;
    font-family: 'JetBrains Mono', 'Fira Code', monospace !important;
    font-variant-numeric: tabular-nums;
    transition: all 0.2s ease;
}

[data-testid="stSidebar"] input:focus {
    border-color: var(--ut-sky) !important;
    outline: none !important;
}

/* Expanders */
[data-testid="stExpander"] {
    background-color: var(--ut-surface) !important;
    border: 1px solid var(--ut-border) !important;
    border-radius: 10px !important;
    margin-bottom: 0.65rem !important;
    transition: all 0.2s ease;
}

[data-testid="stExpander"] summary,
.streamlit-expanderHeader {
    font-weight: 500 !important;
    font-size: 0.85rem !important;
    color: var(--ut-text) !important;
}

/* Primary & Form Submit Buttons (Muted Sage Emerald) */
div[data-testid="stFormSubmitButton"] > button,
div.stButton > button:first-child {
    background: rgba(52, 211, 153, 0.14) !important;
    color: var(--ut-emerald) !important;
    border: 1px solid rgba(52, 211, 153, 0.32) !important;
    border-radius: 8px !important;
    padding: 0.55rem 1.1rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.01em;
    transition: all 0.2s ease !important;
}

div[data-testid="stFormSubmitButton"] > button p,
div.stButton > button:first-child p {
    color: var(--ut-emerald) !important;
    font-weight: 600 !important;
}

div[data-testid="stFormSubmitButton"] > button:hover,
div.stButton > button:first-child:hover {
    background: rgba(52, 211, 153, 0.22) !important;
    border-color: var(--ut-emerald) !important;
    transform: translateY(-1px);
}

/* Download button secondary styling */
div[data-testid="stDownloadButton"] > button {
    background: var(--ut-surface) !important;
    color: var(--ut-text) !important;
    border: 1px solid var(--ut-border) !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
    transition: all 0.2s ease !important;
}

div[data-testid="stDownloadButton"] > button:hover {
    background: var(--ut-elevated) !important;
    border-color: var(--ut-border-hover) !important;
    color: var(--ut-emerald) !important;
}

/* Sticky Top Scrollspy Navigation Bar */
.ut-scrollspy-wrapper {
    position: sticky;
    top: 3.25rem;
    z-index: 95;
    margin-bottom: 1.5rem;
}

.ut-scrollspy-nav {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    background: rgba(17, 24, 39, 0.86);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border: 1px solid var(--ut-border);
    border-radius: 12px;
    padding: 8px 16px;
    transition: all 0.2s ease;
}

.ut-nav-brand {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 0.85rem;
    font-weight: 600;
    color: var(--ut-text);
    letter-spacing: -0.01em;
}

.ut-nav-dot {
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background-color: var(--ut-emerald);
    display: inline-block;
}

.ut-nav-links {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-wrap: wrap;
}

.ut-nav-link {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 6px 14px;
    border-radius: 8px;
    font-size: 0.82rem;
    font-weight: 500;
    color: var(--ut-muted) !important;
    text-decoration: none !important;
    border: 1px solid transparent;
    transition: all 0.2s ease;
    cursor: pointer;
}

.ut-nav-link:hover {
    color: var(--ut-text) !important;
    background: rgba(255, 255, 255, 0.03);
}

.ut-nav-link.active {
    color: var(--ut-text) !important;
    background: var(--ut-elevated);
    border-color: var(--ut-border-hover);
    box-shadow: inset 0 -2px 0 var(--ut-emerald);
}

/* Section Anchors */
.ut-section-anchor {
    scroll-margin-top: 76px;
    padding-top: 1.25rem;
    margin-bottom: 1rem;
    border-bottom: 1px solid var(--ut-border);
    padding-bottom: 0.65rem;
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
}

.ut-section-title {
    font-size: 1.05rem;
    font-weight: 600;
    color: var(--ut-text);
    letter-spacing: -0.015em;
    margin: 0;
}

.ut-section-subtitle {
    font-size: 0.80rem;
    color: var(--ut-muted);
    margin: 0;
}

/* Minimalist Instrument Header Strip */
.ut-header, .tv-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    background: var(--ut-surface);
    border: 1px solid var(--ut-border);
    border-radius: 12px;
    padding: 16px 22px;
    margin-bottom: 18px;
    transition: all 0.2s ease;
}

.ut-header-left, .tv-header-left {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
}

.ut-brand, .tv-brand {
    font-size: 0.95rem;
    font-weight: 600;
    color: var(--ut-text);
    letter-spacing: -0.01em;
}

.ut-ticker-badge, .tv-ticker-badge {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.88rem;
    font-weight: 600;
    color: var(--ut-text);
    background: var(--ut-elevated);
    border: 1px solid var(--ut-border-hover);
    padding: 4px 10px;
    border-radius: 6px;
}

.ut-meta, .tv-meta {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.78rem;
    color: var(--ut-muted);
}

.ut-header-right, .tv-header-right {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
}

.ut-price-block, .tv-price-block {
    display: flex;
    align-items: baseline;
    gap: 8px;
}

.ut-price, .tv-price {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 1.18rem;
    font-weight: 600;
    color: var(--ut-text);
}

.ut-chg-pos, .tv-chg-pos {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.82rem;
    font-weight: 500;
    color: var(--ut-emerald);
}

.ut-chg-neg, .tv-chg-neg {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.82rem;
    font-weight: 500;
    color: var(--ut-crimson);
}

/* Muted Pill Badges */
.ut-pill, .tv-pill {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.73rem;
    font-weight: 500;
    padding: 3px 10px;
    border-radius: 999px;
    letter-spacing: 0.02em;
    white-space: nowrap;
}

.ut-pill-win, .ut-pill-live, .ut-pill-bull, .tv-pill-live, .tv-pill-bull {
    color: var(--ut-emerald);
    background: var(--ut-emerald-bg);
    border: 1px solid rgba(52, 211, 153, 0.22);
}

.ut-pill-loss, .ut-pill-bear, .tv-pill-bear {
    color: var(--ut-crimson);
    background: var(--ut-crimson-bg);
    border: 1px solid rgba(248, 113, 113, 0.22);
}

.ut-pill-open, .ut-pill-synth, .tv-pill-synth {
    color: var(--ut-amber);
    background: var(--ut-amber-bg);
    border: 1px solid rgba(251, 191, 36, 0.22);
}

/* Bento Grid Performance Report */
.ut-bento-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 1.5rem;
}

@media (max-width: 1100px) {
    .ut-bento-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

@media (max-width: 640px) {
    .ut-bento-grid {
        grid-template-columns: 1fr;
    }
}

.ut-bento-card {
    background: var(--ut-surface);
    border: 1px solid var(--ut-border);
    border-radius: 12px;
    padding: 18px 20px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    transition: all 0.2s ease;
}

.ut-bento-card:hover {
    background: var(--ut-elevated);
    border-color: var(--ut-border-hover);
}

.ut-bento-focal {
    grid-column: span 2;
    background: linear-gradient(180deg, #151D2A 0%, #111827 100%);
    padding: 22px 24px;
}

@media (max-width: 640px) {
    .ut-bento-focal {
        grid-column: span 1;
    }
}

.ut-card-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
}

.ut-card-label {
    font-size: 0.74rem;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ut-muted);
}

.ut-card-value-lg {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 1.85rem;
    font-weight: 600;
    line-height: 1.15;
    margin-bottom: 8px;
    letter-spacing: -0.02em;
}

.ut-card-value {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 1.32rem;
    font-weight: 600;
    line-height: 1.2;
    margin-bottom: 6px;
    color: var(--ut-text);
}

.ut-card-sub {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.76rem;
    color: var(--ut-muted);
}

.ut-val-pos, .kpi-val-pos { color: var(--ut-emerald) !important; }
.ut-val-neg, .kpi-val-neg { color: var(--ut-crimson) !important; }
.ut-val-amber, .kpi-val-amber { color: var(--ut-amber) !important; }
.ut-val-sky, .kpi-val-sky { color: var(--ut-sky) !important; }
.ut-val-neutral, .kpi-val-neutral { color: var(--ut-text) !important; }

/* Simulator Summary Grid */
.ut-sim-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
    margin: 12px 0 18px 0;
}

@media (max-width: 1024px) {
    .ut-sim-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

.ut-sim-card {
    background: var(--ut-surface);
    border: 1px solid var(--ut-border);
    border-radius: 12px;
    padding: 16px 20px;
    transition: all 0.2s ease;
}

.ut-sim-card:hover {
    background: var(--ut-elevated);
    border-color: var(--ut-border-hover);
}

/* Minimalist HTML Trade Table */
.ut-table-container {
    background: var(--ut-surface);
    border: 1px solid var(--ut-border);
    border-radius: 12px;
    max-height: 440px;
    overflow-y: auto;
    margin-top: 10px;
    margin-bottom: 16px;
}

.ut-trade-table {
    width: 100%;
    border-collapse: collapse;
    text-align: left;
    font-size: 0.84rem;
}

.ut-trade-table thead th {
    position: sticky;
    top: 0;
    z-index: 2;
    background: var(--ut-elevated);
    color: var(--ut-muted);
    font-size: 0.73rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    padding: 12px 16px;
    border-bottom: 1px solid var(--ut-border);
}

.ut-trade-table tbody tr {
    border-bottom: 1px solid var(--ut-border);
    transition: background-color 0.2s ease;
}

.ut-trade-table tbody tr:last-child {
    border-bottom: none;
}

.ut-trade-table tbody tr:hover {
    background-color: rgba(255, 255, 255, 0.025);
}

.ut-trade-table td {
    padding: 12px 16px;
    color: var(--ut-text);
    vertical-align: middle;
}

.ut-mono-num {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
}

.ut-text-right {
    text-align: right;
}

/* Legacy KPI & Secondary Grid Support */
.kpi-grid, .sec-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 14px;
}

.kpi-card, .sec-card {
    background: var(--ut-surface);
    border: 1px solid var(--ut-border);
    border-radius: 10px;
    padding: 14px 16px;
    transition: all 0.2s ease;
}

.kpi-label, .sec-label {
    font-size: 0.72rem;
    font-weight: 500;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: var(--ut-muted);
    margin-bottom: 6px;
}

.kpi-value {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 1.42rem;
    font-weight: 600;
    margin-bottom: 4px;
}

.sec-value {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 1.05rem;
    font-weight: 600;
    color: var(--ut-text);
}

.kpi-sub {
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-variant-numeric: tabular-nums;
    font-size: 0.74rem;
    color: var(--ut-dim);
}
</style>
        """,
        unsafe_allow_html=True,
    )


# =============================================================================
# SCROLLSPY NAVIGATION & SECTION ANCHORS
# =============================================================================
def render_scrollspy_nav() -> None:
    """Renders sticky top Scrollspy navigation bar and IntersectionObserver script."""
    nav_html = (
        '<div class="ut-scrollspy-wrapper">'
        '<nav class="ut-scrollspy-nav" aria-label="Section Navigation">'
        '<div class="ut-nav-brand">'
        '<span class="ut-nav-dot"></span>'
        '<span>QUANT TERMINAL</span>'
        '</div>'
        '<div class="ut-nav-links">'
        '<a class="ut-nav-link active" href="#section-overview" data-target="section-overview">Overview</a>'
        '<a class="ut-nav-link" href="#section-chart" data-target="section-chart">Chart</a>'
        '<a class="ut-nav-link" href="#section-simulator" data-target="section-simulator">Simulator</a>'
        '<a class="ut-nav-link" href="#section-trades" data-target="section-trades">Trade Report</a>'
        '</div>'
        '</nav>'
        '</div>'
    )
    st.markdown(nav_html, unsafe_allow_html=True)

    observer_js = """
    <script>
    (function() {
        try {
            const doc = window.parent.document;
            if (!doc) return;

            const navLinks = Array.from(doc.querySelectorAll('.ut-nav-link[data-target]'));
            const sectionIds = ['section-overview', 'section-chart', 'section-simulator', 'section-trades'];

            function setActive(id) {
                navLinks.forEach(link => {
                    if (link.getAttribute('data-target') === id) {
                        link.classList.add('active');
                    } else {
                        link.classList.remove('active');
                    }
                });
            }

            navLinks.forEach(link => {
                if (link.dataset.boundScroll) return;
                link.dataset.boundScroll = '1';
                link.addEventListener('click', function(e) {
                    const targetId = this.getAttribute('data-target');
                    const targetEl = doc.getElementById(targetId);
                    if (targetEl) {
                        e.preventDefault();
                        setActive(targetId);
                        targetEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
                    }
                });
            });

            if (window.parent._utScrollObserver) {
                window.parent._utScrollObserver.disconnect();
            }

            const observer = new IntersectionObserver((entries) => {
                const visible = entries
                    .filter(e => e.isIntersecting)
                    .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
                if (visible.length > 0) {
                    setActive(visible[0].target.id);
                }
            }, {
                root: null,
                rootMargin: '-12% 0px -68% 0px',
                threshold: [0, 0.1, 0.25]
            });

            sectionIds.forEach(id => {
                const el = doc.getElementById(id);
                if (el) observer.observe(el);
            });

            window.parent._utScrollObserver = observer;
        } catch (err) {
            // Ignore cross-origin or sandboxed iframe restrictions gracefully
        }
    })();
    </script>
    """
    components.html(observer_js, height=0)


def render_section_anchor(section_id: str, title: str, subtitle: str = "") -> None:
    """Renders a clean minimalist section header with scroll-margin anchor."""
    safe_id = html.escape(section_id)
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle)
    sub_html = f'<p class="ut-section-subtitle">{safe_sub}</p>' if safe_sub else ""
    markup = (
        f'<div id="{safe_id}" class="ut-section-anchor">'
        f'<h2 class="ut-section-title">{safe_title}</h2>'
        f"{sub_html}"
        "</div>"
    )
    st.markdown(markup, unsafe_allow_html=True)


# =============================================================================
# HEADER & BENTO OVERVIEW COMPONENTS
# =============================================================================
def render_terminal_header(
    symbol: str,
    df_res: pd.DataFrame,
    is_real: bool,
    open_positions: int,
    start_date_str: str,
    end_date_str: str,
) -> None:
    """Renders a minimalist instrument status strip inside #section-overview."""
    safe_symbol = html.escape(symbol)
    last_close = float(df_res["close"].iloc[-1]) if not df_res.empty else 0.0
    prev_close = float(df_res["close"].iloc[-2]) if len(df_res) > 1 else last_close
    pct_chg = ((last_close - prev_close) / prev_close) if prev_close else 0.0
    chg_cls = "ut-chg-pos" if pct_chg >= 0 else "ut-chg-neg"
    chg_sign = "+" if pct_chg >= 0 else ""

    regime_up = bool(df_res["Regime_Up"].iloc[-1]) if ("Regime_Up" in df_res.columns and not df_res.empty) else False
    regime_cls = "ut-pill-bull" if regime_up else "ut-pill-bear"
    regime_lbl = "Bull Regime · HMA20 > 50" if regime_up else "Bear Regime · HMA20 ≤ 50"

    source_cls = "ut-pill-live" if is_real else "ut-pill-synth"
    source_lbl = "● Live Feed" if is_real else "● Synthetic"

    bars_count = len(df_res)

    markup = (
        '<div class="ut-header">'
        '<div class="ut-header-left">'
        f'<span class="ut-ticker-badge">{safe_symbol}</span>'
        f'<span class="ut-pill {source_cls}">{source_lbl}</span>'
        f'<span class="ut-meta">{html.escape(start_date_str)} → {html.escape(end_date_str)} · {bars_count:,} bars</span>'
        "</div>"
        '<div class="ut-header-right">'
        '<div class="ut-price-block">'
        f'<span class="ut-price">{last_close:,.2f}</span>'
        f'<span class="{chg_cls}">{chg_sign}{pct_chg:.2%}</span>'
        "</div>"
        f'<span class="ut-pill {regime_cls}">{regime_lbl}</span>'
        f'<span class="ut-meta">Open: <strong style="color:#F1F5F9;">{open_positions}</strong></span>'
        "</div>"
        "</div>"
    )
    st.markdown(markup, unsafe_allow_html=True)


def compute_compounded_simulation(df_trades: pd.DataFrame, starting_capital: float) -> dict:
    """
    Pure sequential trade-by-trade compounding simulation on df_trades.
    Never re-runs the strategy backtest.

    For each chronological trade:
      - FULL_CLOSE: pre-trade Amount = current balance, then balance = balance * (1.0 + pnl_pct)
      - OPEN: pre-trade Amount = current balance (balance unchanged)
    """
    init_cap = float(starting_capital)
    balance = init_cap
    equity_curve: list[float] = [init_cap]

    if df_trades is None or df_trades.empty:
        empty_df = pd.DataFrame(columns=list(df_trades.columns) + ["Amount"] if df_trades is not None else ["Amount"])
        return {
            "starting_capital": init_cap,
            "final_balance": init_cap,
            "net_profit_usd": 0.0,
            "net_return_pct": 0.0,
            "max_dd_pct": 0.0,
            "max_dd_usd": 0.0,
            "equity_curve": equity_curve,
            "trades_with_amount": empty_df,
        }

    trades_copy = df_trades.copy()
    amounts: list[float] = []

    for _, row in trades_copy.iterrows():
        action = str(row.get("Action", "")).upper()
        pnl_raw = row.get("PnL %", 0.0)
        pnl_pct = float(pnl_raw) if pd.notna(pnl_raw) else 0.0

        # Record pre-trade allocation
        amounts.append(balance)

        if action == "FULL_CLOSE":
            balance = balance * (1.0 + pnl_pct)
            equity_curve.append(balance)

    trades_copy["Amount"] = amounts

    eq_arr = np.asarray(equity_curve, dtype=float)
    peaks = np.maximum.accumulate(eq_arr)
    dd_pct_arr = np.where(peaks > 0, (eq_arr - peaks) / peaks, 0.0)
    dd_usd_arr = eq_arr - peaks

    max_dd_pct = float(np.min(dd_pct_arr)) if len(dd_pct_arr) > 0 else 0.0
    max_dd_usd = float(np.min(dd_usd_arr)) if len(dd_usd_arr) > 0 else 0.0

    net_profit_usd = balance - init_cap
    net_return_pct = (net_profit_usd / init_cap) if init_cap > 0 else 0.0

    return {
        "starting_capital": init_cap,
        "final_balance": float(balance),
        "net_profit_usd": float(net_profit_usd),
        "net_return_pct": float(net_return_pct),
        "max_dd_pct": max_dd_pct,
        "max_dd_usd": max_dd_usd,
        "equity_curve": [float(v) for v in equity_curve],
        "trades_with_amount": trades_copy,
    }


def render_bento_overview(
    full_closed: pd.DataFrame,
    open_positions: int,
    initial_capital: float = 1000.0,
) -> dict:
    """
    Computes and renders a responsive Bento Grid Performance Report:
      - 2 Large Focal Cards: Net Profit (% and $) and Max Drawdown (% and $)
      - 6 Supporting Cards: Win Rate, Total Trades, Sharpe Ratio, Profit Factor, Avg R:R, Expectancy
    """
    sim = compute_compounded_simulation(full_closed, initial_capital)
    total_return = sim["net_return_pct"]
    net_profit_usd = sim["net_profit_usd"]
    max_dd = sim["max_dd_pct"]
    max_dd_usd = sim["max_dd_usd"]

    total_trades = len(full_closed) if full_closed is not None else 0
    if total_trades > 0 and "PnL %" in full_closed.columns:
        pnl = full_closed["PnL %"].astype(float)
        wins_series = pnl[pnl > 0]
        losses_series = pnl[pnl <= 0]
        wins = int(len(wins_series))
        losses = int(len(losses_series))
        win_rate = wins / total_trades

        avg_win = float(wins_series.mean()) if wins > 0 else 0.0
        avg_loss = float(abs(losses_series.mean())) if losses > 0 else 0.0
        avg_rr = (avg_win / avg_loss) if avg_loss > 0 else 0.0

        gross_win = float(wins_series.sum())
        gross_loss = float(abs(losses_series.sum()))
        profit_factor = (gross_win / gross_loss) if gross_loss > 0 else 0.0

        expectancy = float(pnl.mean())
        std = float(pnl.std(ddof=1)) if total_trades > 1 else 0.0
        sharpe = (expectancy / std * np.sqrt(total_trades)) if (pd.notna(std) and std > 0) else 0.0
    else:
        wins = 0
        losses = 0
        win_rate = 0.0
        avg_rr = 0.0
        profit_factor = 0.0
        expectancy = 0.0
        sharpe = 0.0

    ret_pos = total_return >= 0
    ret_cls = "ut-val-pos" if ret_pos else "ut-val-neg"
    ret_badge_cls = "ut-pill-win" if ret_pos else "ut-pill-loss"
    ret_badge_txt = "Profitable" if ret_pos else "Net Loss"
    ret_sign = "+" if total_return > 0 else ""
    usd_sign = "+" if net_profit_usd >= 0 else "-"

    dd_cls = "ut-val-neg" if max_dd < 0 else "ut-val-neutral"
    dd_usd_fmt = f"-${abs(max_dd_usd):,.2f}" if max_dd_usd < 0 else "$0.00"

    wr_cls = "ut-val-pos" if win_rate >= 0.5 else ("ut-val-amber" if win_rate > 0 else "ut-val-neutral")
    pf_cls = "ut-val-pos" if profit_factor >= 1.25 else ("ut-val-amber" if profit_factor >= 1.0 else "ut-val-neutral")
    exp_cls = "ut-val-pos" if expectancy > 0 else ("ut-val-neg" if expectancy < 0 else "ut-val-neutral")
    exp_sign = "+" if expectancy > 0 else ""

    bento_html = (
        '<div class="ut-bento-grid">'
        # Focal Card 1: Net Profit (spans 2 cols)
        '<div class="ut-bento-card ut-bento-focal">'
        '<div class="ut-card-header">'
        '<span class="ut-card-label">Net Profit</span>'
        f'<span class="ut-pill {ret_badge_cls}">{ret_badge_txt}</span>'
        "</div>"
        f'<div class="ut-card-value-lg {ret_cls}">{ret_sign}{total_return:.2%}</div>'
        f'<div class="ut-card-sub">{usd_sign}${abs(net_profit_usd):,.2f} on ${initial_capital:,.0f} base · Final ${sim["final_balance"]:,.2f}</div>'
        "</div>"
        # Focal Card 2: Max Drawdown (spans 2 cols)
        '<div class="ut-bento-card ut-bento-focal">'
        '<div class="ut-card-header">'
        '<span class="ut-card-label">Max Drawdown</span>'
        '<span class="ut-pill ut-pill-loss">Peak-to-Trough</span>'
        "</div>"
        f'<div class="ut-card-value-lg {dd_cls}">{max_dd:.2%}</div>'
        f'<div class="ut-card-sub">Max equity pullback: {dd_usd_fmt}</div>'
        "</div>"
        # Supporting Card 1: Win Rate
        '<div class="ut-bento-card">'
        '<div class="ut-card-header"><span class="ut-card-label">Win Rate</span></div>'
        f'<div class="ut-card-value {wr_cls}">{win_rate:.1%}</div>'
        f'<div class="ut-card-sub">{wins}W / {losses}L closed</div>'
        "</div>"
        # Supporting Card 2: Total Trades
        '<div class="ut-bento-card">'
        '<div class="ut-card-header"><span class="ut-card-label">Total Trades</span></div>'
        f'<div class="ut-card-value">{total_trades}</div>'
        f'<div class="ut-card-sub">{open_positions} open / holding</div>'
        "</div>"
        # Supporting Card 3: Sharpe Ratio
        '<div class="ut-bento-card">'
        '<div class="ut-card-header"><span class="ut-card-label">Sharpe Ratio</span></div>'
        f'<div class="ut-card-value">{sharpe:.2f}</div>'
        '<div class="ut-card-sub">Risk-adjusted trade return</div>'
        "</div>"
        # Supporting Card 4: Profit Factor
        '<div class="ut-bento-card">'
        '<div class="ut-card-header"><span class="ut-card-label">Profit Factor</span></div>'
        f'<div class="ut-card-value {pf_cls}">{profit_factor:.2f}</div>'
        '<div class="ut-card-sub">Gross Win / Gross Loss</div>'
        "</div>"
        # Supporting Card 5: Avg R:R
        '<div class="ut-bento-card">'
        '<div class="ut-card-header"><span class="ut-card-label">Avg R:R</span></div>'
        f'<div class="ut-card-value">{avg_rr:.2f}x</div>'
        '<div class="ut-card-sub">Avg Win / Avg Loss</div>'
        "</div>"
        # Supporting Card 6: Expectancy
        '<div class="ut-bento-card">'
        '<div class="ut-card-header"><span class="ut-card-label">Expectancy</span></div>'
        f'<div class="ut-card-value {exp_cls}">{exp_sign}{expectancy:.2%}</div>'
        '<div class="ut-card-sub">Mean return per trade</div>'
        "</div>"
        "</div>"
    )
    st.markdown(bento_html, unsafe_allow_html=True)

    return {
        "total_return": total_return,
        "net_profit_usd": net_profit_usd,
        "final_balance": sim["final_balance"],
        "max_dd": max_dd,
        "max_dd_usd": max_dd_usd,
        "win_rate": win_rate,
        "wins": wins,
        "losses": losses,
        "total_trades": total_trades,
        "open_positions": open_positions,
        "sharpe": sharpe,
        "profit_factor": profit_factor,
        "avg_rr": avg_rr,
        "expectancy": expectancy,
    }


def render_simulator_summary(sim_result: dict) -> None:
    """Renders clean minimalist metric cards for the Compounding Capital Simulator."""
    start_cap = float(sim_result.get("starting_capital", 1000.0))
    final_bal = float(sim_result.get("final_balance", start_cap))
    net_usd = float(sim_result.get("net_profit_usd", 0.0))
    net_pct = float(sim_result.get("net_return_pct", 0.0))
    dd_pct = float(sim_result.get("max_dd_pct", 0.0))
    dd_usd = float(sim_result.get("max_dd_usd", 0.0))

    pnl_pos = net_usd >= 0
    pnl_cls = "ut-val-pos" if pnl_pos else "ut-val-neg"
    pnl_sign = "+" if net_usd >= 0 else "-"
    pct_sign = "+" if net_pct > 0 else ""

    dd_cls = "ut-val-neg" if dd_pct < 0 else "ut-val-neutral"
    dd_usd_str = f"-${abs(dd_usd):,.2f}" if dd_usd < 0 else "$0.00"

    html_cards = (
        '<div class="ut-sim-grid">'
        '<div class="ut-sim-card">'
        '<div class="ut-card-label">Starting Capital</div>'
        f'<div class="ut-card-value">${start_cap:,.2f}</div>'
        '<div class="ut-card-sub">Initial allocation</div>'
        "</div>"
        '<div class="ut-sim-card">'
        '<div class="ut-card-label">Final Compounded Balance</div>'
        f'<div class="ut-card-value {pnl_cls}">${final_bal:,.2f}</div>'
        '<div class="ut-card-sub">100% equity rollover</div>'
        "</div>"
        '<div class="ut-sim-card">'
        '<div class="ut-card-label">Net Dollar PnL</div>'
        f'<div class="ut-card-value {pnl_cls}">{pnl_sign}${abs(net_usd):,.2f}</div>'
        f'<div class="ut-card-sub">{pct_sign}{net_pct:.2%} cumulative return</div>'
        "</div>"
        '<div class="ut-sim-card">'
        '<div class="ut-card-label">Peak Dollar Drawdown</div>'
        f'<div class="ut-card-value {dd_cls}">{dd_usd_str}</div>'
        f'<div class="ut-card-sub">{dd_pct:.2%} max underwater</div>'
        "</div>"
        "</div>"
    )
    st.markdown(html_cards, unsafe_allow_html=True)


# =============================================================================
# MINIMALIST HTML TRADE TABLE
# =============================================================================
def render_minimalist_trade_table(
    df_trades: pd.DataFrame,
    starting_capital: float = 1000.0,
) -> pd.DataFrame:
    """
    Renders a sleek, scrollable HTML trade table (max-height: 440px) with 4 columns:
      1. Date (YYYY-MM-DD)
      2. Status (Win / Loss / Holding / Open pill badge)
      3. Amount ($1,234.56 pre-trade compounded allocation)
      4. PnL (%) (+3.42%, -1.15% rounded to 2 decimal places)

    Returns the clean 4-column DataFrame for CSV export.
    """
    export_cols = ["Date", "Status", "Amount", "PnL (%)"]
    if df_trades is None or df_trades.empty:
        st.markdown(
            '<div class="ut-table-container" style="padding: 28px; text-align: center; color: #94A3B8;">'
            "No trades match the current filter criteria."
            "</div>",
            unsafe_allow_html=True,
        )
        return pd.DataFrame(columns=export_cols)

    if "Amount" in df_trades.columns:
        working_df = df_trades.copy()
    else:
        working_df = compute_compounded_simulation(df_trades, starting_capital)["trades_with_amount"]

    rows_html: list[str] = []
    export_rows: list[dict[str, str]] = []

    for _, row in working_df.iterrows():
        action = str(row.get("Action", "")).upper()
        pnl_raw = row.get("PnL %", 0.0)
        pnl_dec = float(pnl_raw) if pd.notna(pnl_raw) else 0.0
        pnl_pct_val = round(pnl_dec * 100.0, 2)

        # Date resolution: Exit Date for closed trades, Entry Date for open trades
        raw_date = row.get("Exit Date") if action == "FULL_CLOSE" else row.get("Entry Date")
        if pd.isna(raw_date):
            raw_date = row.get("Entry Date")
        ts = pd.to_datetime(raw_date, errors="coerce")
        date_str = ts.strftime("%Y-%m-%d") if pd.notna(ts) else "—"

        # Status badge & PnL color
        if action == "OPEN":
            status_label = "Holding / Open"
            badge_cls = "ut-pill-open"
            pnl_cls = "ut-val-amber"
        elif pnl_dec > 0:
            status_label = "Win"
            badge_cls = "ut-pill-win"
            pnl_cls = "ut-val-pos"
        else:
            status_label = "Loss"
            badge_cls = "ut-pill-loss"
            pnl_cls = "ut-val-neg"

        amt_val = float(row.get("Amount", starting_capital))
        amt_str = f"${amt_val:,.2f}"
        pnl_str = f"{pnl_pct_val:+.2f}%"

        export_rows.append(
            {
                "Date": date_str,
                "Status": status_label,
                "Amount": amt_str,
                "PnL (%)": pnl_str,
            }
        )

        rows_html.append(
            "<tr>"
            f'<td class="ut-mono-num">{html.escape(date_str)}</td>'
            f'<td><span class="ut-pill {badge_cls}">{html.escape(status_label)}</span></td>'
            f'<td class="ut-mono-num ut-text-right">{html.escape(amt_str)}</td>'
            f'<td class="ut-mono-num ut-text-right {pnl_cls}">{html.escape(pnl_str)}</td>'
            "</tr>"
        )

    table_html = (
        '<div class="ut-table-container">'
        '<table class="ut-trade-table">'
        "<thead>"
        "<tr>"
        "<th>Date</th>"
        "<th>Status</th>"
        '<th class="ut-text-right">Amount</th>'
        '<th class="ut-text-right">PnL (%)</th>'
        "</tr>"
        "</thead>"
        "<tbody>"
        + "".join(rows_html)
        + "</tbody>"
        "</table>"
        "</div>"
    )
    st.markdown(table_html, unsafe_allow_html=True)

    return pd.DataFrame(export_rows, columns=export_cols)


# =============================================================================
# BACKWARD-COMPATIBLE WRAPPERS
# =============================================================================
def render_kpi_cards(
    total_return: float,
    win_rate: float,
    avg_rr: float,
    max_dd: float,
    total_trades: int,
    wins: int,
    final_capital: float,
    open_positions: int,
) -> None:
    """Backward-compatible wrapper for legacy callers."""
    ret_positive = total_return >= 0
    ret_val_cls = "kpi-val-pos" if ret_positive else "kpi-val-neg"
    ret_sign = "+" if total_return > 0 else ""
    wr_val_cls = "kpi-val-pos" if win_rate >= 0.5 else ("kpi-val-amber" if win_rate > 0 else "kpi-val-neutral")
    rr_val_cls = "kpi-val-pos" if avg_rr >= 1.5 else ("kpi-val-sky" if avg_rr > 0 else "kpi-val-neutral")
    dd_val_cls = "kpi-val-neg" if max_dd < 0 else "kpi-val-neutral"
    losses = max(0, total_trades - wins)

    cards_html = (
        '<div class="kpi-grid">'
        '<div class="kpi-card">'
        '<div class="kpi-label">Total Return</div>'
        f'<div class="kpi-value {ret_val_cls}">{ret_sign}{total_return:.2%}</div>'
        f'<div class="kpi-sub">Eq: ${final_capital:,.2f}</div>'
        "</div>"
        '<div class="kpi-card">'
        '<div class="kpi-label">Win Rate</div>'
        f'<div class="kpi-value {wr_val_cls}">{win_rate:.1%}</div>'
        f'<div class="kpi-sub">{wins}W / {losses}L closed</div>'
        "</div>"
        '<div class="kpi-card">'
        '<div class="kpi-label">Avg R:R</div>'
        f'<div class="kpi-value {rr_val_cls}">{avg_rr:.2f}x</div>'
        '<div class="kpi-sub">Avg Win / Avg Loss</div>'
        "</div>"
        '<div class="kpi-card">'
        '<div class="kpi-label">Max Drawdown</div>'
        f'<div class="kpi-value {dd_val_cls}">{max_dd:.2%}</div>'
        '<div class="kpi-sub">Peak-to-trough risk</div>'
        "</div>"
        '<div class="kpi-card">'
        '<div class="kpi-label">Closed Trades</div>'
        f'<div class="kpi-value kpi-val-neutral">{total_trades}</div>'
        f'<div class="kpi-sub">{open_positions} open MTM</div>'
        "</div>"
        "</div>"
    )
    st.markdown(cards_html, unsafe_allow_html=True)


def render_secondary_metrics(full_closed: pd.DataFrame, open_positions: int) -> None:
    """Backward-compatible secondary metrics strip."""
    if full_closed is None or full_closed.empty:
        profit_factor_str = "0.00"
        expectancy_str = "0.00%"
        best_worst_str = "0.0% / 0.0%"
        avg_bars_str = "0.0 bars"
        sharpe_str = "0.00"
    else:
        pnl = full_closed["PnL %"]
        gross_win = pnl[pnl > 0].sum()
        gross_loss = abs(pnl[pnl <= 0].sum())
        pf = (gross_win / gross_loss) if gross_loss > 0 else 0.0
        profit_factor_str = f"{pf:.2f}"
        exp = pnl.mean()
        expectancy_str = f"{exp:+.2%}"
        best = pnl.max()
        worst = pnl.min()
        best_worst_str = f"{best:+.1%} / {worst:+.1%}"
        avg_bars = full_closed["Bars Held"].mean() if "Bars Held" in full_closed.columns else 0.0
        avg_bars_str = f"{avg_bars:.1f} bars"
        std = pnl.std(ddof=1) if len(pnl) > 1 else 0.0
        trade_sharpe = (exp / std) if (pd.notna(std) and std > 0) else 0.0
        sharpe_str = f"{trade_sharpe:.2f}"

    markup = (
        '<div class="sec-grid">'
        f'<div class="sec-card"><div class="sec-label">Profit Factor</div><div class="sec-value">{profit_factor_str}</div></div>'
        f'<div class="sec-card"><div class="sec-label">Expectancy / Trade</div><div class="sec-value">{expectancy_str}</div></div>'
        f'<div class="sec-card"><div class="sec-label">Per-Trade Sharpe</div><div class="sec-value">{sharpe_str}</div></div>'
        f'<div class="sec-card"><div class="sec-label">Best / Worst Trade</div><div class="sec-value">{best_worst_str}</div></div>'
        f'<div class="sec-card"><div class="sec-label">Avg Hold · Open</div><div class="sec-value">{avg_bars_str} · {open_positions}</div></div>'
        "</div>"
    )
    st.markdown(markup, unsafe_allow_html=True)


# =============================================================================
# CHARTS (MINIMALIST LOW-GLARE DARK PALETTE)
# =============================================================================
def build_technical_chart(
    df_res: pd.DataFrame,
    show_hma: bool = True,
    show_trailing: bool = True,
    show_signals: bool = True,
    show_atr: bool = True,
) -> go.Figure:
    """Builds a synchronized minimalist multi-pane technical chart."""
    rows = 3 if show_atr else 2
    row_heights = [0.66, 0.19, 0.15] if show_atr else [0.76, 0.24]

    fig = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.022,
        row_heights=row_heights,
    )

    # 1. Candlesticks
    fig.add_trace(
        go.Candlestick(
            x=df_res.index,
            open=df_res["open"],
            high=df_res["high"],
            low=df_res["low"],
            close=df_res["close"],
            name="Price",
            increasing=dict(line=dict(color=PALETTE["emerald"], width=1), fillcolor=PALETTE["emerald"]),
            decreasing=dict(line=dict(color=PALETTE["crimson"], width=1), fillcolor=PALETTE["crimson"]),
        ),
        row=1,
        col=1,
    )

    # 2. HMA20 & HMA50
    if show_hma:
        fig.add_trace(
            go.Scatter(
                x=df_res.index,
                y=df_res["HMA20"],
                line=dict(color=PALETTE["sky"], width=1.5),
                name="HMA20",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=df_res.index,
                y=df_res["HMA50"],
                line=dict(color=PALETTE["amber"], width=1.5),
                name="HMA50",
            ),
            row=1,
            col=1,
        )

    # 3. Trailing Stop overlay
    if show_trailing and "Trailing_Stop" in df_res.columns:
        trail_series = df_res["Trailing_Stop"].copy()
        trail_series[trail_series.isna()] = np.nan
        fig.add_trace(
            go.Scatter(
                x=df_res.index,
                y=trail_series,
                line=dict(color=PALETTE["orange"], width=1.3, dash="dot"),
                name="Trailing Stop",
                connectgaps=False,
            ),
            row=1,
            col=1,
        )

    # 4. Crisp Buy / Sell markers
    if show_signals:
        buys = df_res[df_res["Executed_Buy"]] if "Executed_Buy" in df_res.columns else pd.DataFrame()
        sells = df_res[df_res["Executed_Sell"]] if "Executed_Sell" in df_res.columns else pd.DataFrame()

        if not buys.empty:
            fig.add_trace(
                go.Scatter(
                    x=buys.index,
                    y=buys["low"] * 0.985,
                    mode="markers",
                    marker=dict(
                        symbol="triangle-up",
                        size=11,
                        color=PALETTE["emerald"],
                        line=dict(width=1.0, color="#0B0F17"),
                    ),
                    customdata=buys["Buy_Reason"] if "Buy_Reason" in buys.columns else None,
                    hovertemplate="<b>BUY</b> %{x|%Y-%m-%d}<br>Price: %{y:.2f}<extra></extra>",
                    name="Buy",
                ),
                row=1,
                col=1,
            )

        if not sells.empty:
            fig.add_trace(
                go.Scatter(
                    x=sells.index,
                    y=sells["high"] * 1.015,
                    mode="markers",
                    marker=dict(
                        symbol="triangle-down",
                        size=11,
                        color=PALETTE["crimson"],
                        line=dict(width=1.0, color="#0B0F17"),
                    ),
                    hovertemplate="<b>SELL</b> %{x|%Y-%m-%d}<br>Price: %{y:.2f}<extra></extra>",
                    name="Sell",
                ),
                row=1,
                col=1,
            )

    # Last price horizontal dashed guide
    if not df_res.empty:
        last_close = float(df_res["close"].iloc[-1])
        fig.add_hline(
            y=last_close,
            line_dash="dot",
            line_width=1,
            line_color="rgba(148, 163, 184, 0.35)",
            row=1,
            col=1,
        )

    # 5. Volume Bars & Vol MA (Row 2)
    vol_colors = [
        "rgba(52, 211, 153, 0.45)" if c >= o else "rgba(248, 113, 113, 0.45)"
        for c, o in zip(df_res["close"], df_res["open"])
    ]
    fig.add_trace(
        go.Bar(
            x=df_res.index,
            y=df_res["volume"],
            marker_color=vol_colors,
            marker_line_width=0,
            name="Volume",
        ),
        row=2,
        col=1,
    )
    if "Vol_MA" in df_res.columns:
        fig.add_trace(
            go.Scatter(
                x=df_res.index,
                y=df_res["Vol_MA"],
                line=dict(color="#94A3B8", width=1.1),
                name="Vol MA",
            ),
            row=2,
            col=1,
        )

    # 6. Synchronized ATR Subplot (Row 3)
    if show_atr and "ATR" in df_res.columns:
        fig.add_trace(
            go.Scatter(
                x=df_res.index,
                y=df_res["ATR"],
                line=dict(color=PALETTE["violet"], width=1.3),
                fill="tozeroy",
                fillcolor=PALETTE["violet_soft"],
                name="ATR",
            ),
            row=3,
            col=1,
        )

    fig.update_layout(
        template="plotly_dark",
        height=650,
        margin=dict(l=8, r=12, t=52, b=8),
        paper_bgcolor=PALETTE["bg_surface"],
        plot_bgcolor=PALETTE["bg_surface"],
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#0B0F17",
            bordercolor="#1E293B",
            font=dict(family="JetBrains Mono, monospace", size=11, color="#F1F5F9"),
        ),
        xaxis_rangeslider_visible=False,
        showlegend=True,
        legend=dict(
            orientation="h",
            yanchor="top",
            y=1.08,
            xanchor="left",
            x=0.22,
            bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter, sans-serif", size=11, color="#94A3B8"),
        ),
        dragmode="pan",
    )

    fig.update_xaxes(
        showgrid=True,
        gridcolor=PALETTE["grid"],
        gridwidth=1,
        zeroline=False,
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        spikecolor="rgba(148, 163, 184, 0.28)",
        spikethickness=1,
        spikedash="dot",
        rangebreaks=[dict(bounds=["sat", "mon"])],
        tickfont=dict(family="JetBrains Mono, monospace", size=10, color="#94A3B8"),
    )

    fig.update_xaxes(
        rangeselector=dict(
            buttons=[
                dict(count=1, label="1Y", step="year", stepmode="backward"),
                dict(count=3, label="3M", step="month", stepmode="backward"),
                dict(count=1, label="1M", step="month", stepmode="backward"),
                dict(step="all", label="ALL"),
            ],
            bgcolor="#151D2A",
            activecolor="#34D399",
            bordercolor="#1E293B",
            borderwidth=1,
            font=dict(family="JetBrains Mono, monospace", size=10, color="#F1F5F9"),
            x=0,
            xanchor="left",
            y=1.08,
            yanchor="top",
        ),
        row=1,
        col=1,
    )

    fig.update_yaxes(
        side="right",
        showgrid=True,
        gridcolor=PALETTE["grid"],
        gridwidth=1,
        zeroline=False,
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        spikecolor="rgba(148, 163, 184, 0.28)",
        spikethickness=1,
        spikedash="dot",
        tickfont=dict(family="JetBrains Mono, monospace", size=10, color="#94A3B8"),
    )

    fig.update_yaxes(title_text="Price", title_font=dict(size=10, color="#64748B"), row=1, col=1)
    fig.update_yaxes(title_text="Vol", title_font=dict(size=10, color="#64748B"), row=2, col=1)
    if show_atr:
        fig.update_yaxes(title_text="ATR", title_font=dict(size=10, color="#64748B"), row=3, col=1)

    return fig


def build_equity_drawdown_chart(eq_curve: list[float], full_closed: pd.DataFrame) -> go.Figure:
    """Builds a synchronized Dollar Equity Curve & Underwater Drawdown chart."""
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=[0.65, 0.35],
    )

    eq_s = pd.Series(eq_curve, dtype=float)
    peak = eq_s.cummax()
    dd_pct = ((eq_s - peak) / peak.replace(0, np.nan)).fillna(0.0) * 100.0
    x_idx = list(range(len(eq_curve)))

    exit_dates = ["Start"]
    if full_closed is not None and not full_closed.empty and "Exit Date" in full_closed.columns:
        exit_dates.extend(
            pd.to_datetime(full_closed["Exit Date"], errors="coerce")
            .dt.strftime("%Y-%m-%d")
            .fillna("—")
            .tolist()
        )

    is_gain = len(eq_curve) > 0 and eq_curve[-1] >= eq_curve[0]
    line_col = PALETTE["emerald"] if is_gain else PALETTE["crimson"]
    fill_col = PALETTE["emerald_soft"] if is_gain else PALETTE["crimson_soft"]

    fig.add_trace(
        go.Scatter(
            x=x_idx,
            y=eq_curve,
            mode="lines+markers",
            marker=dict(size=4.5, color=line_col),
            line=dict(color=line_col, width=2.0),
            fill="tozeroy",
            fillcolor=fill_col,
            customdata=exit_dates,
            hovertemplate="Trade #%{x} (%{customdata})<br>Equity: $%{y:,.2f}<extra></extra>",
            name="Equity ($)",
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=x_idx,
            y=dd_pct,
            mode="lines",
            line=dict(color=PALETTE["crimson"], width=1.5),
            fill="tozeroy",
            fillcolor=PALETTE["crimson_soft"],
            customdata=exit_dates,
            hovertemplate="Trade #%{x} (%{customdata})<br>Drawdown: %{y:.2f}%<extra></extra>",
            name="Drawdown %",
        ),
        row=2,
        col=1,
    )

    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=8, r=12, t=20, b=10),
        paper_bgcolor=PALETTE["bg_surface"],
        plot_bgcolor=PALETTE["bg_surface"],
        showlegend=False,
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#0B0F17",
            bordercolor="#1E293B",
            font=dict(family="JetBrains Mono, monospace", size=11, color="#F1F5F9"),
        ),
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor=PALETTE["grid"],
        zeroline=False,
        tickfont=dict(family="JetBrains Mono, monospace", size=10, color="#94A3B8"),
    )
    fig.update_xaxes(title_text="Closed Trade #", title_font=dict(size=10, color="#64748B"), row=2, col=1)
    fig.update_yaxes(
        side="right",
        showgrid=True,
        gridcolor=PALETTE["grid"],
        zeroline=False,
        tickfont=dict(family="JetBrains Mono, monospace", size=10, color="#94A3B8"),
    )
    fig.update_yaxes(
        title_text="Equity ($)",
        tickprefix="$",
        tickformat=",.0f",
        title_font=dict(size=10, color="#64748B"),
        row=1,
        col=1,
    )
    fig.update_yaxes(title_text="DD %", title_font=dict(size=10, color="#64748B"), row=2, col=1)
    return fig


def build_trade_pnl_chart(full_closed: pd.DataFrame) -> go.Figure:
    """Builds a per-trade PnL % bar chart colored in Muted Sage Emerald / Coral Crimson."""
    pnls = (full_closed["PnL %"] * 100.0).tolist() if (full_closed is not None and not full_closed.empty) else []
    trade_nums = list(range(1, len(pnls) + 1))
    colors = [PALETTE["emerald"] if v > 0 else PALETTE["crimson"] for v in pnls]
    reasons = (
        full_closed["Exit Reason"].tolist()
        if (full_closed is not None and "Exit Reason" in full_closed.columns)
        else [""] * len(pnls)
    )

    fig = go.Figure(
        go.Bar(
            x=trade_nums,
            y=pnls,
            marker_color=colors,
            marker_line_width=0,
            customdata=reasons,
            hovertemplate="Trade #%{x}<br>PnL: %{y:+.2f}%<br>%{customdata}<extra></extra>",
            name="Trade PnL %",
        )
    )
    fig.add_hline(y=0, line_color="rgba(148, 163, 184, 0.28)", line_width=1)

    fig.update_layout(
        template="plotly_dark",
        height=400,
        margin=dict(l=8, r=12, t=20, b=10),
        paper_bgcolor=PALETTE["bg_surface"],
        plot_bgcolor=PALETTE["bg_surface"],
        showlegend=False,
        hoverlabel=dict(
            bgcolor="#0B0F17",
            bordercolor="#1E293B",
            font=dict(family="JetBrains Mono, monospace", size=11, color="#F1F5F9"),
        ),
    )
    fig.update_xaxes(
        title_text="Closed Trade #",
        title_font=dict(size=10, color="#64748B"),
        showgrid=True,
        gridcolor=PALETTE["grid"],
        tickfont=dict(family="JetBrains Mono, monospace", size=10, color="#94A3B8"),
    )
    fig.update_yaxes(
        side="right",
        title_text="PnL %",
        title_font=dict(size=10, color="#64748B"),
        showgrid=True,
        gridcolor=PALETTE["grid"],
        zeroline=False,
        tickfont=dict(family="JetBrains Mono, monospace", size=10, color="#94A3B8"),
    )
    return fig


# =============================================================================
# LEGACY TRADE LOG STYLING (BACKWARD COMPATIBILITY)
# =============================================================================
def prepare_trade_log_display(df_trades: pd.DataFrame):
    """Formats dates, numeric precision, and conditional highlighting for legacy Trade Log callers."""
    df_display = df_trades.copy()

    for col in ("Entry Date", "Exit Date"):
        if col in df_display.columns:
            df_display[col] = (
                pd.to_datetime(df_display[col], errors="coerce")
                .dt.strftime("%Y-%m-%d")
                .fillna("—")
            )

    if "PnL %" in df_display.columns:
        df_display["PnL %"] = (df_display["PnL %"] * 100.0).round(2)

    highlight_cols = {"PnL %", "Action", "Status"}
    cols = list(df_display.columns)

    def row_style(row):
        action = row.get("Action", "")
        pnl = row.get("PnL %", 0)

        if action == "FULL_CLOSE":
            if pd.notna(pnl) and pnl > 0:
                cell_css = "background-color: rgba(52, 211, 153, 0.12); color: #34D399; font-weight: 600;"
                row_css = "background-color: rgba(52, 211, 153, 0.03);"
            else:
                cell_css = "background-color: rgba(248, 113, 113, 0.12); color: #F87171; font-weight: 600;"
                row_css = "background-color: rgba(248, 113, 113, 0.03);"
        elif action == "OPEN":
            cell_css = "background-color: rgba(251, 191, 36, 0.12); color: #FBBF24; font-weight: 600;"
            row_css = "background-color: rgba(251, 191, 36, 0.03);"
        else:
            return [""] * len(cols)

        return [cell_css if col in highlight_cols else row_css for col in cols]

    styled_df = df_display.style.apply(row_style, axis=1)

    numeric_cols = [c for c in ("Entry Price", "Exit Price", "PnL %", "Bars Held") if c in df_display.columns]
    if numeric_cols:
        styled_df = styled_df.set_properties(
            subset=numeric_cols,
            **{"text-align": "right", "font-family": "'JetBrains Mono', monospace"},
        )

    return df_display, styled_df
