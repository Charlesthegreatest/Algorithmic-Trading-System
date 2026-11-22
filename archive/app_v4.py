import sys
sys.stdout.reconfigure(encoding="utf-8")

from datetime import date, timedelta

import pandas as pd
import streamlit as st

from strategy import (
    fetch_historical_data,
    calculate_indicators,
    generate_signals_and_backtest,
)
from ui_theme import (
    inject_terminal_css,
    render_scrollspy_nav,
    render_section_anchor,
    render_terminal_header,
    render_bento_overview,
    compute_compounded_simulation,
    render_simulator_summary,
    render_minimalist_trade_table,
    build_technical_chart,
    build_equity_drawdown_chart,
    build_trade_pnl_chart,
)

# ==========================================
# CONFIGURATION & PAGE SETUP
# ==========================================
st.set_page_config(layout="wide", page_title="Quant Dashboard v4", page_icon="📈")
inject_terminal_css()


# ==========================================
# CACHED FUNCTIONS
# ==========================================
@st.cache_data(ttl=3600)
def load_data(symbol: str, start_date: str, end_date: str):
    return fetch_historical_data(symbol, start_date, end_date)


@st.cache_data(ttl=3600)
def get_indicators(df: pd.DataFrame, params: dict):
    return calculate_indicators(df, params)


@st.cache_data(ttl=3600)
def get_signals(df_calc: pd.DataFrame, params: dict):
    return generate_signals_and_backtest(df_calc, params)


# ==========================================
# SIDEBAR CONTROLS
# ==========================================
def render_sidebar():
    """Renders collapsible Control Center sidebar while preserving all inputs."""
    st.sidebar.markdown("### 📥 Data Ingestion")
    symbol = st.sidebar.text_input("Ticker Symbol", "FPT").strip().upper()
    col_d1, col_d2 = st.sidebar.columns(2)
    with col_d1:
        start_date = st.date_input("Start Date", date.today() - timedelta(days=365 * 2))
    with col_d2:
        end_date = st.date_input("End Date", date.today())

    with st.spinner("Fetching data..."):
        df_raw, is_real, err_msg = load_data(
            symbol,
            start_date.strftime("%Y-%m-%d"),
            end_date.strftime("%Y-%m-%d"),
        )

    if not df_raw.empty and not is_real:
        st.sidebar.warning(f"Using synthetic data — {err_msg}")

    st.sidebar.markdown("---")
    st.sidebar.markdown("### ⚙️ Strategy Parameters")

    with st.sidebar.form("settings_form"):
        with st.expander("🎯 Position Management", expanded=True):
            p_max_concurrent = st.slider("Max Concurrent Trades", 1, 10, 3)

        with st.expander("📈 Entry Settings", expanded=True):
            p_vol_mult = st.slider(
                "Volume Multiplier",
                1.0,
                3.0,
                1.2,
                0.1,
                help="Buy only when Volume > this × Vol_MA20",
            )

        with st.expander("🛡️ Risk / Stop Settings", expanded=True):
            p_init_atr = st.slider(
                "Initial Stop ATR Multiplier",
                1.0,
                4.0,
                2.0,
                0.1,
                help="Entry SL = Close − (this × ATR)",
            )
            p_trail_atr = st.slider(
                "Trailing Stop ATR Multiplier",
                1.5,
                5.0,
                2.5,
                0.1,
                help="Trail SL = Highest_High − (this × ATR). Only moves UP.",
            )

        with st.expander("⚙️ Advanced Indicators", expanded=False):
            p_vol_win = st.number_input("Vol MA Window", value=20, step=1)
            p_atr_per = st.number_input("ATR Period", value=14, step=1)

        submitted = st.form_submit_button("🚀 Run Backtest", width="stretch")

    with st.sidebar.expander("📖 Strategy Rules (v4.00)", expanded=False):
        st.markdown(
            """
- **Trend + Volume Entry:** `Close > HMA20 > HMA50` & `Vol > mult × Vol_MA`
- **Initial Stop (L1):** `Entry − init_ATR × ATR`
- **Trailing Stop (L2):** Ratchet-only `Highest_High − trail_ATR × ATR`
- **Trend Break (L3):** `Close < HMA50` (after T+2 settlement)
            """
        )

    params = {
        "vol_win": int(p_vol_win),
        "atr_period": int(p_atr_per),
        "vol_mult": float(p_vol_mult),
        "init_atr_mult": float(p_init_atr),
        "trail_atr_mult": float(p_trail_atr),
        "max_concurrent": int(p_max_concurrent),
    }

    return symbol, start_date, end_date, df_raw, is_real, err_msg, params, submitted


# ==========================================
# INTERACTIVE SIMULATOR & TRADE REPORT FRAGMENT
# ==========================================
@st.fragment
def render_simulator_and_trades(
    symbol: str,
    df_trades: pd.DataFrame,
    full_closed: pd.DataFrame,
) -> None:
    """Renders Section 3 (Compounding Simulator) and Section 4 (Minimalist Trade Report)
    inside an isolated Streamlit fragment so capital slider changes update instantaneously."""
    # ── Section 3: Interactive Compounding Simulator (#section-simulator) ──
    render_section_anchor(
        "section-simulator",
        "Simulator",
        "Sequential trade-by-trade compounding capital simulator",
    )

    sim_capital = st.slider(
        "Starting Capital ($)",
        min_value=1000,
        max_value=10000,
        value=2500,
        step=100,
        format="$%d",
        key="sim_capital",
    )

    sim_res = compute_compounded_simulation(df_trades, float(sim_capital))
    render_simulator_summary(sim_res)

    if len(full_closed) > 0:
        col_eq, col_dist = st.columns([1.15, 0.85], gap="medium")
        with col_eq:
            fig_eq = build_equity_drawdown_chart(sim_res["equity_curve"], full_closed)
            st.plotly_chart(fig_eq, width="stretch", config={"displaylogo": False})

        with col_dist:
            fig_pnl = build_trade_pnl_chart(full_closed)
            st.plotly_chart(fig_pnl, width="stretch", config={"displaylogo": False})
    else:
        st.info("No closed trades yet to compute equity curve and drawdown analytics.")

    # ── Section 4: Minimalist Trade Report (#section-trades) ───────────────
    render_section_anchor(
        "section-trades",
        "Trade Report",
        f"Execution log · {len(df_trades)} trades",
    )

    if not df_trades.empty:
        trades_with_amt = sim_res["trades_with_amount"]

        f1, f2, f3 = st.columns([1.3, 2.2, 1.0])
        status_filter = f1.selectbox(
            "Status Filter",
            options=["All", "Win", "Loss", "Holding / Open"],
            index=0,
        )
        reason_query = f2.text_input(
            "Search Reason",
            value="",
            placeholder="Filter Entry/Exit reason...",
        ).strip()

        filtered_trades = trades_with_amt.copy()
        if status_filter == "Win":
            filtered_trades = filtered_trades[
                (filtered_trades["Action"] == "FULL_CLOSE")
                & (filtered_trades["PnL %"] > 0)
            ]
        elif status_filter == "Loss":
            filtered_trades = filtered_trades[
                (filtered_trades["Action"] == "FULL_CLOSE")
                & (filtered_trades["PnL %"] <= 0)
            ]
        elif status_filter == "Holding / Open":
            filtered_trades = filtered_trades[filtered_trades["Action"] == "OPEN"]

        if reason_query:
            entry_col = (
                filtered_trades["Entry Reason"].astype(str)
                if "Entry Reason" in filtered_trades.columns
                else pd.Series("", index=filtered_trades.index)
            )
            exit_col = (
                filtered_trades["Exit Reason"].astype(str)
                if "Exit Reason" in filtered_trades.columns
                else pd.Series("", index=filtered_trades.index)
            )
            mask = entry_col.str.contains(
                reason_query, case=False, na=False
            ) | exit_col.str.contains(reason_query, case=False, na=False)
            filtered_trades = filtered_trades[mask]

        export_df = render_minimalist_trade_table(filtered_trades, float(sim_capital))

        with f3:
            st.markdown("<div style='height: 1.72rem;'></div>", unsafe_allow_html=True)
            csv_bytes = export_df.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Export CSV",
                data=csv_bytes,
                file_name=f"{symbol}_trades.csv",
                mime="text/csv",
                width="stretch",
            )
    else:
        st.info("No trades executed. Try loosening the Volume Multiplier.")


# ==========================================
# MAIN UI (SINGLE-PAGE VERTICAL SCROLL FLOW)
# ==========================================
def main():
    symbol, start_date, end_date, df_raw, is_real, err_msg, params, submitted = render_sidebar()

    if df_raw.empty:
        st.error(f"Failed to load data for {symbol}.")
        return

    # ── Calculate (100% preserved pipeline) ──────────────────────────
    with st.spinner("Processing strategy..."):
        df_calc = get_indicators(df_raw, params)
        df_res, df_trades = get_signals(df_calc, params)

    full_closed = (
        df_trades[df_trades["Action"] == "FULL_CLOSE"]
        if not df_trades.empty
        else pd.DataFrame()
    )
    open_trades = (
        df_trades[df_trades["Action"] == "OPEN"]
        if not df_trades.empty
        else pd.DataFrame()
    )

    # ── Sticky Top Scrollspy Navigation ──────────────────────────────
    render_scrollspy_nav()

    # ── Section 1: Overview (#section-overview) ──────────────────────
    render_section_anchor(
        "section-overview",
        "Overview",
        "Backtest performance summary & risk profile",
    )
    render_terminal_header(
        symbol=symbol,
        df_res=df_res,
        is_real=is_real,
        open_positions=len(open_trades),
        start_date_str=start_date.strftime("%Y-%m-%d"),
        end_date_str=end_date.strftime("%Y-%m-%d"),
    )
    render_bento_overview(
        full_closed,
        len(open_trades),
        initial_capital=float(st.session_state.get("sim_capital", 2500)),
    )

    # ── Section 2: Chart (#section-chart) ────────────────────────────
    render_section_anchor(
        "section-chart",
        "Chart",
        "Price action, Hull moving averages, ATR trailing stops & execution markers",
    )
    c1, c2, c3, c4, _ = st.columns([1.2, 1.2, 1.3, 1.1, 3.2])
    show_hma = c1.checkbox("HMA 20 / 50", value=True)
    show_trailing = c2.checkbox("Trailing Stop", value=True)
    show_signals = c3.checkbox("Buy / Sell Markers", value=True)
    show_atr = c4.checkbox("ATR Subplot", value=True)

    fig = build_technical_chart(
        df_res=df_res,
        show_hma=show_hma,
        show_trailing=show_trailing,
        show_signals=show_signals,
        show_atr=show_atr,
    )
    st.plotly_chart(
        fig,
        width="stretch",
        config={
            "scrollZoom": True,
            "displayModeBar": "hover",
            "displaylogo": False,
            "modeBarButtonsToRemove": [
                "zoom2d",
                "zoomIn2d",
                "zoomOut2d",
                "select2d",
                "lasso2d",
                "autoScale2d",
            ],
        },
    )

    # ── Section 3 & 4: Simulator + Trade Report Fragment ─────────────
    render_simulator_and_trades(symbol, df_trades, full_closed)


if __name__ == "__main__":
    main()
