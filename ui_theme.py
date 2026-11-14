"""
UI Theme & TradingView-Inspired Terminal Components for Quant Dashboard v4.
Pure presentation layer — zero strategy or data mutation.
"""

from __future__ import annotations

import html
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

# =============================================================================
# DESIGN TOKENS (TradingView-Inspired Dark Palette)
# =============================================================================
PALETTE = {
    "bg_canvas": "#0B0F17",
    "bg_surface": "#111622",
    "bg_elevated": "#161E2E",
    "bg_sidebar": "#0D121B",
    "border_subtle": "rgba(148, 163, 184, 0.14)",
    "border_strong": "rgba(148, 163, 184, 0.28)",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "emerald": "#10B981",
    "emerald_soft": "rgba(16, 185, 129, 0.14)",
    "crimson": "#EF4444",
    "crimson_soft": "rgba(239, 68, 68, 0.14)",
    "sky": "#38BDF8",
    "amber": "#F59E0B",
    "orange": "#FB923C",
    "violet": "#8B5CF6",
    "violet_soft": "rgba(139, 92, 246, 0.14)",
    "grid": "rgba(148, 163, 184, 0.08)",
}


# =============================================================================
# GLOBAL CSS INJECTION
# =============================================================================
def inject_terminal_css() -> None:
    """Injects custom TradingView-inspired dark mode CSS & typography."""
    st.markdown(
        """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

:root {
    --tv-bg: #0B0F17;
    --tv-surface: #111622;
    --tv-elevated: #161E2E;
    --tv-sidebar: #0D121B;
    --tv-border: rgba(148, 163, 184, 0.14);
    --tv-text: #F1F5F9;
    --tv-muted: #94A3B8;
    --tv-emerald: #10B981;
    --tv-crimson: #EF4444;
    --tv-sky: #38BDF8;
    --tv-amber: #F59E0B;
}

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    color: var(--tv-text);
}

.stApp {
    background-color: var(--tv-bg);
    color: var(--tv-text);
}

/* Tighten main container padding for wide terminal density */
.block-container {
    padding-top: 1.1rem !important;
    padding-bottom: 1.5rem !important;
    padding-left: 1.75rem !important;
    padding-right: 1.75rem !important;
    max-width: 100% !important;
}

/* Hide default Streamlit chrome clutter while keeping sidebar toggle */
header[data-testid="stHeader"] {
    background: rgba(11, 15, 23, 0.85) !important;
    backdrop-filter: blur(8px);
    border-bottom: 1px solid var(--tv-border);
}

h1, h2, h3, h4 {
    color: var(--tv-text) !important;
    font-weight: 600 !important;
    letter-spacing: -0.015em;
}

/* Sidebar styling */
[data-testid="stSidebar"],
[data-testid="stSidebar"] > div:first-child,
[data-testid="stSidebarContent"] {
    background-color: var(--tv-sidebar) !important;
    border-right: 1px solid var(--tv-border);
}

[data-testid="stSidebar"] .block-container,
[data-testid="stSidebarUserContent"] {
    padding-top: 1rem !important;
}

[data-testid="stSidebar"] label,
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] span,
[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: var(--tv-text) !important;
}

[data-testid="stSidebar"] input {
    color: var(--tv-text) !important;
    background-color: #151C2A !important;
    border: 1px solid var(--tv-border) !important;
    border-radius: 8px !important;
    font-family: 'JetBrains Mono', monospace !important;
}

/* Expanders */
[data-testid="stExpander"] {
    background-color: rgba(22, 30, 46, 0.55) !important;
    border: 1px solid var(--tv-border) !important;
    border-radius: 10px !important;
    margin-bottom: 0.55rem !important;
}

[data-testid="stExpander"] summary,
.streamlit-expanderHeader {
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    color: var(--tv-text) !important;
}

/* Primary & Form Submit Buttons */
div[data-testid="stFormSubmitButton"] > button,
div.stButton > button:first-child {
    background: linear-gradient(135deg, #10B981 0%, #059669 100%) !important;
    color: #04130D !important;
    border: 1px solid rgba(16, 185, 129, 0.4) !important;
    border-radius: 8px !important;
    padding: 0.55rem 1rem !important;
    font-weight: 700 !important;
    letter-spacing: 0.01em;
    transition: all 0.18s ease !important;
}

div[data-testid="stFormSubmitButton"] > button p,
div.stButton > button:first-child p {
    color: #04130D !important;
    font-weight: 700 !important;
}

div[data-testid="stFormSubmitButton"] > button:hover,
div.stButton > button:first-child:hover {
    filter: brightness(1.08);
    box-shadow: 0 0 18px rgba(16, 185, 129, 0.32);
    transform: translateY(-1px);
}

/* Download button secondary styling */
div[data-testid="stDownloadButton"] > button {
    background: var(--tv-elevated) !important;
    color: var(--tv-text) !important;
    border: 1px solid var(--tv-border) !important;
    border-radius: 8px !important;
    font-weight: 500 !important;
}

div[data-testid="stDownloadButton"] > button:hover {
    border-color: var(--tv-sky) !important;
    color: var(--tv-sky) !important;
}

/* TradingView-style Tabs */
div[data-baseweb="tab-list"] {
    gap: 6px;
    background-color: var(--tv-surface);
    padding: 5px;
    border-radius: 10px;
    border: 1px solid var(--tv-border);
    margin-bottom: 0.75rem;
}

button[data-baseweb="tab"] {
    border-radius: 7px !important;
    padding: 0.45rem 1rem !important;
    font-weight: 600 !important;
    font-size: 0.86rem !important;
    color: var(--tv-muted) !important;
    background: transparent !important;
    border: none !important;
    transition: all 0.15s ease;
}

button[data-baseweb="tab"]:hover {
    color: var(--tv-text) !important;
    background: rgba(255, 255, 255, 0.04) !important;
}

button[data-baseweb="tab"][aria-selected="true"] {
    color: var(--tv-text) !important;
    background: var(--tv-elevated) !important;
    box-shadow: inset 0 -2px 0 var(--tv-emerald);
}

div[data-baseweb="tab-highlight"] {
    display: none !important;
}

/* Terminal Top Banner */
.tv-header {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    background: linear-gradient(180deg, #131A26 0%, #101520 100%);
    border: 1px solid var(--tv-border);
    border-radius: 12px;
    padding: 12px 18px;
    margin-bottom: 12px;
}

.tv-header-left {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
}

.tv-brand {
    font-size: 1.05rem;
    font-weight: 700;
    color: #F8FAFC;
    letter-spacing: -0.02em;
}

.tv-ticker-badge {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.92rem;
    font-weight: 700;
    color: #38BDF8;
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.28);
    padding: 3px 10px;
    border-radius: 6px;
}

.tv-meta {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.78rem;
    color: var(--tv-muted);
}

.tv-header-right {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 14px;
}

.tv-price-block {
    display: flex;
    align-items: baseline;
    gap: 8px;
}

.tv-price {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.15rem;
    font-weight: 700;
    color: #F8FAFC;
}

.tv-chg-pos {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.82rem;
    font-weight: 600;
    color: #10B981;
}

.tv-chg-neg {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.82rem;
    font-weight: 600;
    color: #EF4444;
}

.tv-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
    font-weight: 600;
    padding: 3px 9px;
    border-radius: 999px;
    letter-spacing: 0.03em;
}

.tv-pill-live {
    color: #10B981;
    background: rgba(16, 185, 129, 0.12);
    border: 1px solid rgba(16, 185, 129, 0.28);
}

.tv-pill-synth {
    color: #F59E0B;
    background: rgba(245, 158, 11, 0.12);
    border: 1px solid rgba(245, 158, 11, 0.28);
}

.tv-pill-bull {
    color: #10B981;
    background: rgba(16, 185, 129, 0.12);
    border: 1px solid rgba(16, 185, 129, 0.25);
}

.tv-pill-bear {
    color: #EF4444;
    background: rgba(239, 68, 68, 0.12);
    border: 1px solid rgba(239, 68, 68, 0.25);
}

/* KPI Grid */
.kpi-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 14px;
}

@media (max-width: 1100px) {
    .kpi-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

.kpi-card {
    background: linear-gradient(180deg, #141B29 0%, #101622 100%);
    border: 1px solid var(--tv-border);
    border-radius: 10px;
    padding: 13px 16px;
    transition: transform 0.15s ease, border-color 0.15s ease;
    position: relative;
    overflow: hidden;
}

.kpi-card:hover {
    transform: translateY(-2px);
    border-color: rgba(148, 163, 184, 0.30);
}

.kpi-accent-pos { border-top: 2px solid #10B981; }
.kpi-accent-neg { border-top: 2px solid #EF4444; }
.kpi-accent-sky { border-top: 2px solid #38BDF8; }
.kpi-accent-amber { border-top: 2px solid #F59E0B; }
.kpi-accent-neutral { border-top: 2px solid #64748B; }

.kpi-label {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #94A3B8;
    margin-bottom: 6px;
}

.kpi-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.48rem;
    font-weight: 700;
    line-height: 1.15;
    margin-bottom: 6px;
}

.kpi-val-pos { color: #10B981; }
.kpi-val-neg { color: #EF4444; }
.kpi-val-neutral { color: #F1F5F9; }
.kpi-val-sky { color: #38BDF8; }
.kpi-val-amber { color: #F59E0B; }

.kpi-sub {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
    color: #64748B;
}

/* Secondary compact metrics strip */
.sec-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 10px;
    margin-bottom: 14px;
}

@media (max-width: 1100px) {
    .sec-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr));
    }
}

.sec-card {
    background: #111622;
    border: 1px solid var(--tv-border);
    border-radius: 8px;
    padding: 10px 14px;
}

.sec-label {
    font-size: 0.70rem;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #94A3B8;
    margin-bottom: 4px;
}

.sec-value {
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.08rem;
    font-weight: 600;
    color: #F1F5F9;
}

/* DataFrame Monospace & Surface */
[data-testid="stDataFrame"] {
    --gdg-font-family: 'JetBrains Mono', monospace;
    --gdg-bg-cell: #111622;
    --gdg-bg-header: #161E2E;
    --gdg-border-color: rgba(148, 163, 184, 0.14);
    border: 1px solid var(--tv-border);
    border-radius: 10px;
    overflow: hidden;
}

.dataframe {
    font-family: 'JetBrains Mono', monospace !important;
}

/* Subtle section panel */
.tv-panel-title {
    font-size: 0.85rem;
    font-weight: 600;
    color: #CBD5E1;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    margin: 4px 0 8px 0;
}
</style>
        """,
        unsafe_allow_html=True,
    )


# =============================================================================
# HEADER & KPI COMPONENTS
# =============================================================================
def render_terminal_header(
    symbol: str,
    df_res: pd.DataFrame,
    is_real: bool,
    open_positions: int,
    start_date_str: str,
    end_date_str: str,
) -> None:
    """Renders a compact TradingView-style top instrument bar."""
    safe_symbol = html.escape(symbol)
    last_close = float(df_res["close"].iloc[-1])
    prev_close = float(df_res["close"].iloc[-2]) if len(df_res) > 1 else last_close
    pct_chg = ((last_close - prev_close) / prev_close) if prev_close else 0.0
    chg_cls = "tv-chg-pos" if pct_chg >= 0 else "tv-chg-neg"
    chg_sign = "+" if pct_chg >= 0 else ""

    regime_up = bool(df_res["Regime_Up"].iloc[-1]) if "Regime_Up" in df_res.columns else False
    regime_cls = "tv-pill-bull" if regime_up else "tv-pill-bear"
    regime_lbl = "BULL REGIME (HMA20>50)" if regime_up else "BEAR REGIME (HMA20≤50)"

    source_cls = "tv-pill-live" if is_real else "tv-pill-synth"
    source_lbl = "● LIVE VCI" if is_real else "● SYNTHETIC"

    bars_count = len(df_res)

    markup = (
        '<div class="tv-header">'
        '<div class="tv-header-left">'
        '<span class="tv-brand">⚡ QUANT TERMINAL v4.0</span>'
        f'<span class="tv-ticker-badge">{safe_symbol}</span>'
        f'<span class="tv-pill {source_cls}">{source_lbl}</span>'
        f'<span class="tv-meta">{start_date_str} → {end_date_str} · {bars_count:,} bars</span>'
        "</div>"
        '<div class="tv-header-right">'
        '<div class="tv-price-block">'
        f'<span class="tv-price">{last_close:,.2f}</span>'
        f'<span class="{chg_cls}">{chg_sign}{pct_chg:.2%}</span>'
        "</div>"
        f'<span class="tv-pill {regime_cls}">{regime_lbl}</span>'
        f'<span class="tv-meta">Open Pos: <strong style="color:#F1F5F9;">{open_positions}</strong></span>'
        "</div>"
        "</div>"
    )
    st.markdown(markup, unsafe_allow_html=True)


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
    """Renders 5 evenly aligned top-level KPI cards with semantic color coding."""
    ret_positive = total_return >= 0
    ret_accent = "kpi-accent-pos" if ret_positive else "kpi-accent-neg"
    ret_val_cls = "kpi-val-pos" if ret_positive else "kpi-val-neg"
    ret_sign = "+" if total_return > 0 else ""

    wr_accent = "kpi-accent-pos" if win_rate >= 0.5 else ("kpi-accent-amber" if win_rate > 0 else "kpi-accent-neutral")
    wr_val_cls = "kpi-val-pos" if win_rate >= 0.5 else ("kpi-val-amber" if win_rate > 0 else "kpi-val-neutral")

    rr_accent = "kpi-accent-pos" if avg_rr >= 1.5 else ("kpi-accent-sky" if avg_rr > 0 else "kpi-accent-neutral")
    rr_val_cls = "kpi-val-pos" if avg_rr >= 1.5 else ("kpi-val-sky" if avg_rr > 0 else "kpi-val-neutral")

    dd_accent = "kpi-accent-neg" if max_dd < 0 else "kpi-accent-neutral"
    dd_val_cls = "kpi-val-neg" if max_dd < 0 else "kpi-val-neutral"

    losses = max(0, total_trades - wins)

    cards_html = (
        '<div class="kpi-grid">'
        # Card 1: Total Return
        f'<div class="kpi-card {ret_accent}">'
        '<div class="kpi-label">Total Return</div>'
        f'<div class="kpi-value {ret_val_cls}">{ret_sign}{total_return:.2%}</div>'
        f'<div class="kpi-sub">Eq: {final_capital:,.0f} (1M base)</div>'
        "</div>"
        # Card 2: Win Rate
        f'<div class="kpi-card {wr_accent}">'
        '<div class="kpi-label">Win Rate</div>'
        f'<div class="kpi-value {wr_val_cls}">{win_rate:.1%}</div>'
        f'<div class="kpi-sub">{wins}W / {losses}L closed</div>'
        "</div>"
        # Card 3: Avg R:R
        f'<div class="kpi-card {rr_accent}">'
        '<div class="kpi-label">Avg R:R</div>'
        f'<div class="kpi-value {rr_val_cls}">{avg_rr:.2f}x</div>'
        '<div class="kpi-sub">Avg Win / Avg Loss</div>'
        "</div>"
        # Card 4: Max Drawdown
        f'<div class="kpi-card {dd_accent}">'
        '<div class="kpi-label">Max Drawdown</div>'
        f'<div class="kpi-value {dd_val_cls}">{max_dd:.2%}</div>'
        '<div class="kpi-sub">Peak-to-trough risk</div>'
        "</div>"
        # Card 5: Closed Trades
        '<div class="kpi-card kpi-accent-sky">'
        '<div class="kpi-label">Closed Trades</div>'
        f'<div class="kpi-value kpi-val-neutral">{total_trades}</div>'
        f'<div class="kpi-sub">{open_positions} open MTM</div>'
        "</div>"
        "</div>"
    )
    st.markdown(cards_html, unsafe_allow_html=True)


def render_secondary_metrics(full_closed: pd.DataFrame, open_positions: int) -> None:
    """Renders secondary trade analytics cards inside the Performance Overview tab."""
    if full_closed.empty:
        profit_factor_str = "0.00"
        expectancy_str = "0.00%"
        best_worst_str = "0.0% / 0.0%"
        avg_bars_str = "0.0d"
        sharpe_str = "0.00"
    else:
        pnl = full_closed["PnL %"]
        gross_win = pnl[pnl > 0].sum()
        gross_loss = abs(pnl[pnl <= 0].sum())
        pf = (gross_win / gross_loss) if gross_loss > 0 else (float("inf") if gross_win > 0 else 0.0)
        profit_factor_str = "∞" if np.isinf(pf) else f"{pf:.2f}"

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
# CHARTS (TRADINGVIEW DARK MODE)
# =============================================================================
def build_technical_chart(
    df_res: pd.DataFrame,
    show_hma: bool = True,
    show_trailing: bool = True,
    show_signals: bool = True,
    show_atr: bool = True,
) -> go.Figure:
    """Builds a synchronized TradingView-style multi-pane technical chart."""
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
                line=dict(color=PALETTE["sky"], width=1.6),
                name="HMA20",
            ),
            row=1,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=df_res.index,
                y=df_res["HMA50"],
                line=dict(color=PALETTE["amber"], width=1.6),
                name="HMA50",
            ),
            row=1,
            col=1,
        )

    # 3. Trailing Stop overlay
    if show_trailing:
        trail_series = df_res["Trailing_Stop"].copy()
        trail_series[trail_series.isna()] = np.nan
        fig.add_trace(
            go.Scatter(
                x=df_res.index,
                y=trail_series,
                line=dict(color=PALETTE["orange"], width=1.4, dash="dot"),
                name="Trailing Stop",
                connectgaps=False,
            ),
            row=1,
            col=1,
        )

    # 4. Crisp Buy / Sell markers
    if show_signals:
        buys = df_res[df_res["Executed_Buy"]]
        sells = df_res[df_res["Executed_Sell"]]

        if not buys.empty:
            fig.add_trace(
                go.Scatter(
                    x=buys.index,
                    y=buys["low"] * 0.985,
                    mode="markers",
                    marker=dict(
                        symbol="triangle-up",
                        size=12,
                        color=PALETTE["emerald"],
                        line=dict(width=1.2, color="#ECFDF5"),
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
                        size=12,
                        color=PALETTE["crimson"],
                        line=dict(width=1.2, color="#FEF2F2"),
                    ),
                    hovertemplate="<b>SELL</b> %{x|%Y-%m-%d}<br>Price: %{y:.2f}<extra></extra>",
                    name="Sell",
                ),
                row=1,
                col=1,
            )

    # Last price horizontal dashed guide
    last_close = float(df_res["close"].iloc[-1])
    fig.add_hline(
        y=last_close,
        line_dash="dot",
        line_width=1,
        line_color="rgba(148, 163, 184, 0.45)",
        row=1,
        col=1,
    )

    # 5. Volume Bars & Vol MA (Row 2)
    vol_colors = [
        "rgba(16, 185, 129, 0.65)" if c >= o else "rgba(239, 68, 68, 0.65)"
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
    fig.add_trace(
        go.Scatter(
            x=df_res.index,
            y=df_res["Vol_MA"],
            line=dict(color="#E2E8F0", width=1.2),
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
                line=dict(color=PALETTE["violet"], width=1.4),
                fill="tozeroy",
                fillcolor="rgba(139, 92, 246, 0.10)",
                name="ATR",
            ),
            row=3,
            col=1,
        )

    # Unified TradingView-style layout
    fig.update_layout(
        template="plotly_dark",
        height=670,
        margin=dict(l=8, r=12, t=55, b=8),
        paper_bgcolor=PALETTE["bg_surface"],
        plot_bgcolor=PALETTE["bg_surface"],
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor="#334155",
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
            font=dict(family="Inter, sans-serif", size=11, color="#CBD5E1"),
        ),
        dragmode="pan",
    )

    # Synchronized axes, soft gridlines, crosshair spikes, weekend rangebreaks
    fig.update_xaxes(
        showgrid=True,
        gridcolor=PALETTE["grid"],
        gridwidth=1,
        zeroline=False,
        showspikes=True,
        spikemode="across",
        spikesnap="cursor",
        spikecolor="rgba(148, 163, 184, 0.35)",
        spikethickness=1,
        spikedash="dot",
        rangebreaks=[dict(bounds=["sat", "mon"])],
        tickfont=dict(family="JetBrains Mono, monospace", size=10, color="#94A3B8"),
    )

    # Range selector on top-left of primary x-axis (separated from ModeBar)
    fig.update_xaxes(
        rangeselector=dict(
            buttons=[
                dict(count=1, label="1Y", step="year", stepmode="backward"),
                dict(count=1, label="1M", step="month", stepmode="backward"),
                dict(count=1, label="1D", step="day", stepmode="backward"),
                dict(count=1, label="1H", step="hour", stepmode="backward"),
            ],
            bgcolor="#161E2E",
            activecolor="#10B981",
            bordercolor="rgba(148, 163, 184, 0.18)",
            borderwidth=1,
            font=dict(family="JetBrains Mono, monospace", size=10, color="#E2E8F0"),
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
        spikecolor="rgba(148, 163, 184, 0.35)",
        spikethickness=1,
        spikedash="dot",
        tickfont=dict(family="JetBrains Mono, monospace", size=10, color="#94A3B8"),
    )

    # Subtle axis titles on left-free labels via y-axis title on right
    fig.update_yaxes(title_text="Price", title_font=dict(size=10, color="#64748B"), row=1, col=1)
    fig.update_yaxes(title_text="Vol", title_font=dict(size=10, color="#64748B"), row=2, col=1)
    if show_atr:
        fig.update_yaxes(title_text="ATR", title_font=dict(size=10, color="#64748B"), row=3, col=1)

    return fig


def build_equity_drawdown_chart(eq_curve: list[float], full_closed: pd.DataFrame) -> go.Figure:
    """Builds a synchronized Equity Curve & Underwater Drawdown chart from closed trades."""
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.06,
        row_heights=[0.65, 0.35],
    )

    eq_s = pd.Series(eq_curve)
    peak = eq_s.cummax()
    dd_pct = ((eq_s - peak) / peak) * 100.0
    x_idx = list(range(len(eq_curve)))

    exit_dates = ["Start"]
    if not full_closed.empty and "Exit Date" in full_closed.columns:
        exit_dates.extend(
            pd.to_datetime(full_closed["Exit Date"], errors="coerce")
            .dt.strftime("%Y-%m-%d")
            .fillna("—")
            .tolist()
        )

    line_col = PALETTE["emerald"] if eq_curve[-1] >= eq_curve[0] else PALETTE["crimson"]
    fill_col = "rgba(16, 185, 129, 0.14)" if eq_curve[-1] >= eq_curve[0] else "rgba(239, 68, 68, 0.14)"

    fig.add_trace(
        go.Scatter(
            x=x_idx,
            y=eq_curve,
            mode="lines+markers",
            marker=dict(size=5, color=line_col),
            line=dict(color=line_col, width=2.2),
            fill="tozeroy",
            fillcolor=fill_col,
            customdata=exit_dates,
            hovertemplate="Trade #%{x} (%{customdata})<br>Equity: %{y:,.0f}<extra></extra>",
            name="Equity",
        ),
        row=1,
        col=1,
    )

    fig.add_trace(
        go.Scatter(
            x=x_idx,
            y=dd_pct,
            mode="lines",
            line=dict(color=PALETTE["crimson"], width=1.6),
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
        height=420,
        margin=dict(l=8, r=12, t=20, b=10),
        paper_bgcolor=PALETTE["bg_surface"],
        plot_bgcolor=PALETTE["bg_surface"],
        showlegend=False,
        hovermode="x unified",
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor="#334155",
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
    fig.update_yaxes(title_text="Equity", title_font=dict(size=10, color="#64748B"), row=1, col=1)
    fig.update_yaxes(title_text="DD %", title_font=dict(size=10, color="#64748B"), row=2, col=1)
    return fig


def build_trade_pnl_chart(full_closed: pd.DataFrame) -> go.Figure:
    """Builds a per-trade PnL % bar chart colored in Emerald/Crimson."""
    pnls = (full_closed["PnL %"] * 100.0).tolist()
    trade_nums = list(range(1, len(pnls) + 1))
    colors = [PALETTE["emerald"] if v > 0 else PALETTE["crimson"] for v in pnls]
    reasons = full_closed["Exit Reason"].tolist() if "Exit Reason" in full_closed.columns else [""] * len(pnls)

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
    fig.add_hline(y=0, line_color="rgba(148, 163, 184, 0.35)", line_width=1)

    fig.update_layout(
        template="plotly_dark",
        height=420,
        margin=dict(l=8, r=12, t=20, b=10),
        paper_bgcolor=PALETTE["bg_surface"],
        plot_bgcolor=PALETTE["bg_surface"],
        showlegend=False,
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor="#334155",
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
# TRADE LOG STYLING
# =============================================================================
def prepare_trade_log_display(df_trades: pd.DataFrame):
    """Formats dates, numeric precision, and conditional highlighting for Trade Log."""
    df_display = df_trades.copy()

    for col in ("Entry Date", "Exit Date"):
        if col in df_display.columns:
            df_display[col] = (
                pd.to_datetime(df_display[col], errors="coerce")
                .dt.strftime("%Y-%m-%d")
                .fillna("—")
            )

    if "PnL %" in df_display.columns:
        df_display["PnL %"] = df_display["PnL %"] * 100.0

    highlight_cols = {"PnL %", "Action", "Status"}
    cols = list(df_display.columns)

    def row_style(row):
        action = row.get("Action", "")
        pnl = row.get("PnL %", 0)

        if action == "FULL_CLOSE":
            if pd.notna(pnl) and pnl > 0:
                cell_css = "background-color: rgba(38, 166, 154, 0.16); color: #00E676; font-weight: 600;"
                row_css = "background-color: rgba(38, 166, 154, 0.05);"
            else:
                cell_css = "background-color: rgba(239, 83, 80, 0.16); color: #FF5252; font-weight: 600;"
                row_css = "background-color: rgba(239, 83, 80, 0.05);"
        elif action == "OPEN":
            cell_css = "background-color: rgba(255, 193, 7, 0.16); color: #FFC107; font-weight: 600;"
            row_css = "background-color: rgba(255, 193, 7, 0.05);"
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

