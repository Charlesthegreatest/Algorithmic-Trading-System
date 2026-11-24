"""
V-ALPHA Quantitative System (VN30 Pilot Edition) — Utilitarian Chartless Quant Terminal.

Pure presentation layer built on native Streamlit 1.67 components:
- Zero Plotly charts, zero custom CSS hacks, zero deprecated `use_container_width`
- Sidebar `st.form("quant_control_form")` + external EOD Parquet updater
- 3 dynamic tabs (`on_change="rerun"`):
  1. Executive Performance & Ablation Matrix
  2. EOD VN30 Cross-Sectional Radar
  3. VN30 30-Ticker Accordion Audit & Active Ledger
"""

from __future__ import annotations

import sys
from datetime import date

import numpy as np
import pandas as pd
import streamlit as st

from config import PARQUET_PATH, VAlphaConfig
from data_manager import load_market_panel, load_panel_metadata, update_market_panel
from engine import BacktestResult, run_ablation_study, run_backtest
from factors import FactorPanel, compute_factors

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

st.set_page_config(
    page_title="V-ALPHA Quant Terminal (VN30)",
    page_icon=":material/analytics:",
    layout="wide",
)


# =============================================================================
# CACHED PIPELINE WRAPPERS
# =============================================================================
@st.cache_data(ttl=3600, max_entries=4)
def cached_load_panel(mtime_ns: int) -> pd.DataFrame:
    """Loads single-file Parquet; key includes file mtime so EOD updates auto-invalidate."""
    _ = mtime_ns
    return load_market_panel(PARQUET_PATH)


@st.cache_data(ttl=3600, max_entries=16)
def cached_compute_factors(mtime_ns: int, cfg: VAlphaConfig) -> FactorPanel:
    panel = cached_load_panel(mtime_ns)
    return compute_factors(panel, cfg)


@st.cache_data(ttl=3600, max_entries=16)
def cached_run_engine(
    mtime_ns: int,
    cfg: VAlphaConfig,
) -> tuple[BacktestResult, pd.DataFrame]:
    factors = cached_compute_factors(mtime_ns, cfg)
    result = run_backtest(factors, cfg)
    ablation_df = run_ablation_study(factors, cfg)
    return result, ablation_df


def _parquet_mtime_ns() -> int:
    return PARQUET_PATH.stat().st_mtime_ns if PARQUET_PATH.exists() else 0


# =============================================================================
# TAB 3 FRAGMENT: 30-TICKER VN30 ACCORDION AUDIT
# =============================================================================
@st.fragment
def render_vn30_accordion(result: BacktestResult) -> None:
    """Isolated fragment for searching, sorting, and inspecting all 30 VN30 tickers."""
    st.subheader("VN30 30-Ticker Audit Accordion")

    c_search, c_sort = st.columns([1.6, 1.4])
    query = c_search.text_input(
        "Search Ticker",
        value="",
        placeholder="Filter VN30 symbol (e.g. FPT, HPG, VCB)...",
        key="audit_search_query",
    ).strip().upper()
    sort_mode = c_sort.selectbox(
        "Sort By",
        options=[
            "Total Trades High-to-Low",
            "Net PnL % High-to-Low",
            "Ticker A-Z",
            "Radar Status",
        ],
        index=0,
        key="audit_sort_mode",
    )

    status_order = {"BUY": 0, "WATCH": 1, "BLOCKED": 2}
    summaries = list(result.ticker_audit.values())
    if query:
        summaries = [s for s in summaries if query in s.ticker]

    if sort_mode == "Total Trades High-to-Low":
        summaries.sort(key=lambda s: (-s.trade_count, -s.net_pnl_pct, s.ticker))
    elif sort_mode == "Net PnL % High-to-Low":
        summaries.sort(key=lambda s: (-s.net_pnl_pct, -s.trade_count, s.ticker))
    elif sort_mode == "Ticker A-Z":
        summaries.sort(key=lambda s: s.ticker)
    else:
        summaries.sort(key=lambda s: (status_order.get(s.latest_status, 9), s.ticker))

    if not summaries:
        st.info("No VN30 tickers match the current search filter.")
        return

    for s in summaries:
        header = (
            f"{s.ticker}  |  Số lệnh: {s.trade_count}  |  "
            f"Lãi/Lỗ ròng: {s.net_pnl_pct:+.2f}%  |  "
            f"Win-rate: {s.win_rate:.0f}%  |  "
            f"Trạng thái: {s.latest_status}"
        )
        exp = st.expander(header, key=f"exp_{s.ticker}", on_change="rerun")
        if exp.open:
            with exp:
                tv_url = f"https://www.tradingview.com/chart/?symbol=HOSE:{s.ticker}"
                if s.trade_count > 0:
                    display_cols = [
                        "Entry Date",
                        "Lot #",
                        "Entry Price",
                        "Exit Date",
                        "Exit Price",
                        "Days",
                        "Exit Reason",
                        "Net PnL %",
                    ]
                    df_t = s.trades_df[display_cols].copy()
                    st.dataframe(
                        df_t,
                        hide_index=True,
                        column_config={
                            "Entry Date": st.column_config.DateColumn("Entry Date", format="YYYY-MM-DD"),
                            "Lot #": st.column_config.NumberColumn("Lot #", format="%d"),
                            "Entry Price": st.column_config.NumberColumn("Entry Price", format="%,.0f"),
                            "Exit Date": st.column_config.DateColumn("Exit Date", format="YYYY-MM-DD"),
                            "Exit Price": st.column_config.NumberColumn("Exit Price", format="%,.0f"),
                            "Days": st.column_config.NumberColumn("Days", format="%d"),
                            "Exit Reason": st.column_config.TextColumn("Exit Reason"),
                            "Net PnL %": st.column_config.NumberColumn("Net PnL %", format="%+.2f%%"),
                        },
                    )
                else:
                    st.caption(
                        f"0 trades — Passed Tier 1 on {s.tier1_days} days, "
                        f"Top 5 RS on {s.tier2_days} days, "
                        f"Squeeze/VCP triggered on {s.tier3_days} days."
                    )
                st.link_button(
                    f"Open HOSE:{s.ticker} on TradingView",
                    url=tv_url,
                    icon=":material/open_in_new:",
                )


# =============================================================================
# MAIN TERMINAL LAYOUT
# =============================================================================
st.title("V-ALPHA Quantitative System · VN30 Pilot")

# --- Sidebar: Data Lake Updater (Outside Form) ---
with st.sidebar:
    st.subheader("Data Lake (VN30 + Index)")
    if st.button("🔄 Update VN30 Data (EOD)", width="stretch", type="secondary"):
        with st.status("Updating VN30 Parquet Data Lake...", expanded=True) as status_box:
            prog = st.progress(0.0)
            log_line = st.empty()

            def _cb(idx: int, total: int, sym: str, msg: str) -> None:
                prog.progress(idx / max(total, 1))
                log_line.caption(f"[{idx}/{total}] {msg}")

            try:
                rep = update_market_panel(progress_cb=_cb)
                cached_load_panel.clear()
                cached_compute_factors.clear()
                cached_run_engine.clear()
                status_box.update(
                    label=f"Updated {rep.succeeded_symbols}/{rep.total_symbols} symbols ({rep.rows_total:,} rows)",
                    state="complete",
                )
                if rep.failed_tickers:
                    st.warning(f"Failed tickers (kept cached data): {', '.join(rep.failed_tickers)}")
            except Exception as exc:
                status_box.update(label="Update failed", state="error")
                st.error(str(exc))

    meta = load_panel_metadata()
    if meta:
        st.caption(
            f"Last EOD: `{meta.get('date_max', '—')}` · "
            f"{int(meta.get('rows_total', 0)):,} rows · "
            f"Sources: `{', '.join(meta.get('sources_used', []))}`"
        )
        if meta.get("citation"):
            st.caption(str(meta["citation"]))
    else:
        st.warning("No local Parquet data yet. Click Update VN30 Data (EOD).")

    st.divider()

# Determine available date bounds for sidebar date picker
mtime_ns = _parquet_mtime_ns()
has_data = mtime_ns > 0
min_avail_date = date(2021, 1, 1)
max_avail_date = date.today()
if has_data:
    panel_preview = cached_load_panel(mtime_ns)
    min_avail_date = panel_preview["Date"].min().date()
    max_avail_date = panel_preview["Date"].max().date()

# --- Sidebar: Strategy Control Form ---
with st.sidebar:
    with st.form("quant_control_form"):
        with st.expander("💰 Capital, Risk & Execution", expanded=True):
            init_cap_m = st.number_input(
                "Initial Capital (Million VND)",
                min_value=100.0,
                max_value=100_000.0,
                value=1_000.0,
                step=100.0,
            )
            max_pos_pct = st.slider("Max Position % (Lot 1)", 5, 50, 20, 5) / 100.0
            risk_pct = st.slider("Risk per Trade %", 0.5, 5.0, 1.5, 0.25) / 100.0
            max_concurrent = st.slider("Max Concurrent Positions", 1, 10, 5, 1)
            slippage_pct = st.slider("Slippage % (per side)", 0.00, 1.00, 0.20, 0.05) / 100.0
            exec_mode = st.selectbox(
                "Execution Mode",
                options=["ATC_CLOSE", "NEXT_OPEN"],
                index=0,
                help="ATC_CLOSE fills at signal Close_t (Master Spec). NEXT_OPEN fills at Open_{t+1} (strict quant-audit).",
            )
            use_custom_dates = st.checkbox("Filter Backtest Date Range", value=False)
            c_d1, c_d2 = st.columns(2)
            bt_start = c_d1.date_input("Start", value=min_avail_date, min_value=min_avail_date, max_value=max_avail_date)
            bt_end = c_d2.date_input("End", value=max_avail_date, min_value=min_avail_date, max_value=max_avail_date)

        with st.expander("🧪 Ablation Switches", expanded=True):
            sw_t1 = st.checkbox("Tier 1: Regime (KAMA / ER / CHOP / ADX)", value=True)
            sw_t2 = st.checkbox("Tier 2: VN30 Top 5 RS & 30B Liq", value=True)
            sw_t3 = st.checkbox("Tier 3: Squeeze / VCP Contraction", value=True)
            sw_be = st.checkbox("Phase 2: Fast Breakeven Ratchet", value=True)
            sw_pyr = st.checkbox("Phase 3: Asymmetric Pyramiding (50/25%)", value=True)
            sw_p4 = st.checkbox("Phase 4: Parabolic / RSI Div Tightening", value=True)

        with st.expander("🎛️ Core Thresholds & Multipliers", expanded=False):
            er_min = st.slider("ER(10) Min", 0.10, 0.60, 0.30, 0.05)
            chop_max = st.slider("CHOP(14) Max", 35.0, 65.0, 52.0, 1.0)
            vol_mult = st.slider("Volume Surge Multiplier", 1.1, 3.0, 1.8, 0.1)
            m1 = st.slider("Phase 1 ATR Multiplier (M1)", 1.5, 4.0, 2.6, 0.1)
            m2 = st.slider("Phase 2 ATR Multiplier (M2)", 1.5, 4.0, 2.6, 0.1)
            m3 = st.slider("Phase 3 ATR Multiplier (M3)", 1.2, 3.5, 2.2, 0.1)
            m4 = st.slider("Phase 4 Tightened Multiplier (M4)", 0.8, 1.5, 1.0, 0.1)

        st.form_submit_button("⚡ Execute V-ALPHA Engine", width="stretch", type="primary")

if not has_data:
    st.info("Local Parquet Data Lake (`data/market_panel.parquet`) is empty. Click **🔄 Update VN30 Data (EOD)** in the sidebar to fetch VN30 history.")
    st.stop()

cfg = VAlphaConfig(
    initial_capital_vnd=float(init_cap_m) * 1_000_000.0,
    max_position_pct=float(max_pos_pct),
    risk_per_trade_pct=float(risk_pct),
    max_concurrent_positions=int(max_concurrent),
    slippage_pct=float(slippage_pct),
    execution_mode=exec_mode,  # type: ignore[arg-type]
    use_tier1_regime=bool(sw_t1),
    use_tier2_rs_rank=bool(sw_t2),
    use_tier3_squeeze=bool(sw_t3),
    use_fast_breakeven=bool(sw_be),
    use_pyramiding=bool(sw_pyr),
    use_phase4_tightening=bool(sw_p4),
    er_min=float(er_min),
    chop_max=float(chop_max),
    vol_surge_mult=float(vol_mult),
    m_phase1=float(m1),
    m_phase2=float(m2),
    m_phase3=float(m3),
    m_phase4=float(m4),
    backtest_start=bt_start.strftime("%Y-%m-%d") if use_custom_dates else None,
    backtest_end=bt_end.strftime("%Y-%m-%d") if use_custom_dates else None,
)

with st.spinner("Running vectorized VN30 factor engine & 4-stage ablation..."):
    result, ablation_df = cached_run_engine(mtime_ns, cfg)

st.caption(
    f"Window: `{result.start_date.strftime('%Y-%m-%d')}` → `{result.end_date.strftime('%Y-%m-%d')}`  ·  "
    f"Execution: `{cfg.execution_mode}`  ·  "
    f"Initial NAV: `{cfg.initial_capital_vnd:,.0f} VND`  ·  "
    f"Final NAV: `{result.kpis['final_nav_vnd']:,.0f} VND`"
)

# =============================================================================
# MAIN WORKSPACE: 3 DYNAMIC UTILITARIAN TABS
# =============================================================================
tab_perf, tab_radar, tab_audit = st.tabs(
    [
        "📊 Executive Performance & Ablation Matrix",
        "📡 EOD VN30 Cross-Sectional Radar",
        "🗂️ VN30 30-Ticker Accordion Audit & Active Ledger",
    ],
    on_change="rerun",
)

# --- TAB 1: Executive Performance & Ablation Matrix ---
if tab_perf.open:
    with tab_perf:
        k = result.kpis
        pf_val = "∞" if np.isinf(k["profit_factor"]) else f"{k['profit_factor']:.2f}"

        with st.container(horizontal=True):
            st.metric("Net Profit %", f"{k['net_profit_pct']:+.2f}%", border=True)
            st.metric("CAGR", f"{k['cagr_pct']:+.2f}%", border=True)
            st.metric("Profit Factor", pf_val, border=True)
            st.metric("Win Rate %", f"{k['win_rate_pct']:.1f}%", border=True)

        with st.container(horizontal=True):
            st.metric("Expectancy (R)", f"{k['expectancy_r']:+.2f}R", border=True)
            st.metric("Max Drawdown %", f"{k['max_drawdown_pct']:.2f}%", border=True)
            st.metric("Sharpe Ratio", f"{k['sharpe_ratio']:.2f}", border=True)
            st.metric("Total Closed Trades", f"{int(k['closed_trades'])}", border=True)

        st.subheader("Cumulative Ablation Matrix")
        st.dataframe(
            ablation_df,
            hide_index=True,
            column_config={
                "Stage": st.column_config.TextColumn("Stage", pinned=True),
                "Net Profit %": st.column_config.NumberColumn("Net Profit %", format="%+.2f%%"),
                "CAGR %": st.column_config.NumberColumn("CAGR %", format="%+.2f%%"),
                "Profit Factor": st.column_config.NumberColumn("Profit Factor", format="%.2f"),
                "Win Rate %": st.column_config.NumberColumn("Win Rate %", format="%.1f%%"),
                "Expectancy (R)": st.column_config.NumberColumn("Expectancy (R)", format="%+.2fR"),
                "Max Drawdown %": st.column_config.NumberColumn("Max Drawdown %", format="%.2f%%"),
                "Sharpe Ratio": st.column_config.NumberColumn("Sharpe Ratio", format="%.2f"),
                "Closed Trades": st.column_config.NumberColumn("Closed Trades", format="%d"),
            },
        )

        col_eq, col_dd = st.columns(2)
        with col_eq:
            with st.container(border=True):
                st.markdown("**Portfolio Equity Curve vs. VN30 (Rebased VND)**")
                st.line_chart(
                    result.equity_df[["Portfolio", "VN30 Benchmark"]],
                    height=220,
                    color=["#34D399", "#60A5FA"],
                )
        with col_dd:
            with st.container(border=True):
                st.markdown("**Underwater Drawdown %**")
                st.line_chart(
                    result.equity_df[["Drawdown %"]],
                    height=220,
                    color=["#F87171"],
                )

# --- TAB 2: EOD VN30 Cross-Sectional Radar ---
if tab_radar.open:
    with tab_radar:
        fc = result.funnel_counts
        with st.container(horizontal=True):
            st.metric("VN30 Universe", f"{fc['universe']}", border=True)
            st.metric("Tier 1 Passed", f"{fc['tier1_passed']}", border=True)
            st.metric("Top 5 RS", f"{fc['top5_rs']}", border=True)
            st.metric("Squeeze/VCP Ready", f"{fc['squeeze_vcp_ready']}", border=True)
            st.metric("BUY Trigger", f"{fc['buy_trigger']}", border=True)

        st.subheader(f"Actionable EOD Radar ({result.end_date.strftime('%Y-%m-%d')})")
        st.dataframe(
            result.radar_df,
            hide_index=True,
            height=580,
            column_config={
                "Ticker": st.column_config.TextColumn("Ticker", pinned=True),
                "Close": st.column_config.NumberColumn("Close (VND)", format="%,.0f"),
                "20D Liq (B VND)": st.column_config.NumberColumn("20D Liq (B VND)", format="%.1f"),
                "RS_Score": st.column_config.NumberColumn("RS_Score", format="%+.2f"),
                "VN30 Rank": st.column_config.NumberColumn("VN30 Rank", format="%d"),
                "ER(10)": st.column_config.NumberColumn("ER(10)", format="%.2f"),
                "CHOP(14)": st.column_config.NumberColumn("CHOP(14)", format="%.1f"),
                "Squeeze/VCP": st.column_config.TextColumn("Squeeze/VCP"),
                "Status": st.column_config.TextColumn("Status"),
                "Initial SL": st.column_config.NumberColumn("Initial SL", format="%,.0f"),
                "Suggested Shares (100-lot)": st.column_config.NumberColumn("Suggested Shares", format="%,d"),
            },
        )

# --- TAB 3: VN30 30-Ticker Accordion Audit & Active Ledger ---
if tab_audit.open:
    with tab_audit:
        st.subheader("Active Multi-Lot Positions")
        if not result.active_positions_df.empty:
            st.dataframe(
                result.active_positions_df,
                hide_index=True,
                column_config={
                    "Ticker": st.column_config.TextColumn("Ticker", pinned=True),
                    "Total Shares": st.column_config.NumberColumn("Total Shares", format="%,d"),
                    "Tradable (T+2.5)": st.column_config.NumberColumn("Tradable (T+2.5)", format="%,d"),
                    "Locked (<T+2.5)": st.column_config.NumberColumn("Locked (<T+2.5)", format="%,d"),
                    "Weighted Avg Cost": st.column_config.NumberColumn("WAC (VND)", format="%,.0f"),
                    "Last Close": st.column_config.NumberColumn("Last Close", format="%,.0f"),
                    "Highest High": st.column_config.NumberColumn("Highest High", format="%,.0f"),
                    "Active SL": st.column_config.NumberColumn("Active SL", format="%,.0f"),
                    "Unrealized PnL %": st.column_config.NumberColumn("Unrealized PnL %", format="%+.2f%%"),
                },
            )
        else:
            st.info("No open positions on the latest bar.")

        st.divider()
        render_vn30_accordion(result)
