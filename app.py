import sys
sys.stdout.reconfigure(encoding="utf-8")

import warnings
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
    render_terminal_header,
    render_kpi_cards,
    render_secondary_metrics,
    build_technical_chart,
    build_equity_drawdown_chart,
    build_trade_pnl_chart,
    prepare_trade_log_display,
)

warnings.filterwarnings("ignore")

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
# MAIN UI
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

    # ── KPI Calculations (100% preserved math) ───────────────────────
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

    win_rate = total_return = max_dd = avg_rr = 0.0
    wins = 0
    total_trades = len(full_closed)
    capital = 1_000_000
    eq_curve = [capital]

    if total_trades > 0:
        wins = len(full_closed[full_closed["PnL %"] > 0])
        win_rate = wins / total_trades
        avg_win = full_closed[full_closed["PnL %"] > 0]["PnL %"].mean()
        avg_loss = full_closed[full_closed["PnL %"] <= 0]["PnL %"].mean()
        avg_win = avg_win if pd.notna(avg_win) else 0.0
        avg_loss = avg_loss if pd.notna(avg_loss) else 0.0
        avg_rr = abs(avg_win / avg_loss) if avg_loss != 0 else 0.0

        for _, t in full_closed.iterrows():
            capital *= 1 + t["PnL %"]
            eq_curve.append(capital)
        total_return = (eq_curve[-1] / 1_000_000) - 1

        eq_s = pd.Series(eq_curve)
        peak = eq_s.cummax()
        max_dd = ((eq_s - peak) / peak).min()

    # ── Zone 1: Terminal Top Header & KPI Strip ──────────────────────
    render_terminal_header(
        symbol=symbol,
        df_res=df_res,
        is_real=is_real,
        open_positions=len(open_trades),
        start_date_str=start_date.strftime("%Y-%m-%d"),
        end_date_str=end_date.strftime("%Y-%m-%d"),
    )

    render_kpi_cards(
        total_return=total_return,
        win_rate=win_rate,
        avg_rr=avg_rr,
        max_dd=max_dd,
        total_trades=total_trades,
        wins=wins,
        final_capital=eq_curve[-1],
        open_positions=len(open_trades),
    )

    # ── Zone 2: Workspace Tabs ───────────────────────────────────────
    tab_chart, tab_perf, tab_trades = st.tabs(
        [
            "📈 Interactive Chart & Signals",
            "📊 Performance Overview",
            f"📋 Trade Execution Log ({len(df_trades)})",
        ]
    )

    # ── TAB 1: Interactive Price, Volume & ATR Terminal ──────────────
    with tab_chart:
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

    # ── TAB 2: Performance Overview & Equity Analytics ───────────────
    with tab_perf:
        render_secondary_metrics(full_closed, len(open_trades))

        if total_trades > 0:
            col_eq, col_dist = st.columns([1.15, 0.85], gap="medium")
            with col_eq:
                st.markdown('<div class="tv-panel-title">Equity Curve & Underwater Drawdown</div>', unsafe_allow_html=True)
                fig_eq = build_equity_drawdown_chart(eq_curve, full_closed)
                st.plotly_chart(fig_eq, width="stretch", config={"displaylogo": False})

            with col_dist:
                st.markdown('<div class="tv-panel-title">Closed Trade PnL % Distribution</div>', unsafe_allow_html=True)
                fig_pnl = build_trade_pnl_chart(full_closed)
                st.plotly_chart(fig_pnl, width="stretch", config={"displaylogo": False})

            if "Exit Reason" in full_closed.columns:
                st.markdown('<div class="tv-panel-title">Exit Layer Breakdown</div>', unsafe_allow_html=True)
                exit_summary = (
                    full_closed.assign(
                        Exit_Layer=full_closed["Exit Reason"].str.replace(
                            r"\s*\([^)]*\)$", "", regex=True
                        )
                    )
                    .groupby("Exit_Layer", as_index=False)
                    .agg(
                        Trades=("PnL %", "count"),
                        Win_Rate=("PnL %", lambda s: (s > 0).mean() * 100.0),
                        Avg_PnL_Pct=("PnL %", lambda s: s.mean() * 100.0),
                        Avg_Bars=("Bars Held", "mean"),
                    )
                )
                st.dataframe(
                    exit_summary,
                    width="stretch",
                    hide_index=True,
                    column_config={
                        "Exit_Layer": st.column_config.TextColumn("Exit Layer"),
                        "Trades": st.column_config.NumberColumn("Trades", format="%d", alignment="right"),
                        "Win_Rate": st.column_config.NumberColumn("Win Rate", format="%.1f%%", alignment="right"),
                        "Avg_PnL_Pct": st.column_config.NumberColumn("Avg PnL %", format="%+.2f%%", alignment="right"),
                        "Avg_Bars": st.column_config.NumberColumn("Avg Bars", format="%.1f", alignment="right"),
                    },
                )
        else:
            st.info("No closed trades yet to compute equity curve and drawdown analytics.")

    # ── TAB 3: Detailed Trade Execution Log ──────────────────────────
    with tab_trades:
        if not df_trades.empty:
            f1, f2, f3, f4 = st.columns([1.2, 1.2, 1.8, 1.0])
            action_filter = f1.selectbox(
                "Action Filter",
                options=["All", "FULL_CLOSE", "OPEN"],
                index=0,
            )
            outcome_filter = f2.selectbox(
                "Outcome Filter",
                options=["All", "Winners (> 0%)", "Losers (≤ 0%)"],
                index=0,
            )
            reason_query = f3.text_input(
                "Search Reason",
                value="",
                placeholder="Filter Entry/Exit reason...",
            ).strip()

            filtered_trades = df_trades.copy()
            if action_filter != "All":
                filtered_trades = filtered_trades[filtered_trades["Action"] == action_filter]
            if outcome_filter == "Winners (> 0%)":
                filtered_trades = filtered_trades[filtered_trades["PnL %"] > 0]
            elif outcome_filter == "Losers (≤ 0%)":
                filtered_trades = filtered_trades[filtered_trades["PnL %"] <= 0]
            if reason_query:
                mask = (
                    filtered_trades["Entry Reason"].astype(str).str.contains(reason_query, case=False, na=False)
                    | filtered_trades["Exit Reason"].astype(str).str.contains(reason_query, case=False, na=False)
                )
                filtered_trades = filtered_trades[mask]

            df_display, styled_df = prepare_trade_log_display(filtered_trades)

            with f4:
                st.markdown("<div style='height: 1.75rem;'></div>", unsafe_allow_html=True)
                csv_bytes = df_display.to_csv(index=False).encode("utf-8")
                st.download_button(
                    label="⬇️ Export CSV",
                    data=csv_bytes,
                    file_name=f"{symbol}_trades.csv",
                    mime="text/csv",
                    width="stretch",
                )

            if not filtered_trades.empty:
                st.dataframe(
                    styled_df,
                    width="stretch",
                    height=470,
                    column_config={
                        "Entry Date": st.column_config.TextColumn("Entry Date"),
                        "Exit Date": st.column_config.TextColumn("Exit Date"),
                        "Entry Price": st.column_config.NumberColumn("Entry Price", format="%.2f", alignment="right"),
                        "Exit Price": st.column_config.NumberColumn("Exit Price", format="%.2f", alignment="right"),
                        "PnL %": st.column_config.NumberColumn("PnL %", format="%+.2f%%", alignment="right"),
                        "Bars Held": st.column_config.NumberColumn("Bars Held", format="%d", alignment="right"),
                        "Entry Reason": st.column_config.TextColumn("Entry Reason", width="large"),
                        "Exit Reason": st.column_config.TextColumn("Exit Reason", width="medium"),
                        "Action": st.column_config.TextColumn("Action"),
                        "Status": st.column_config.TextColumn("Status"),
                    },
                    hide_index=True,
                )
            else:
                st.info("No trades match the selected filters.")
        else:
            st.info("No trades executed. Try loosening the Volume Multiplier.")


if __name__ == "__main__":
    main()
