"""
V-ALPHA Quantitative System — Event-Driven Portfolio Engine, Pyramiding,
4-Phase Monotonic Ratchet Stop-Loss, HOSE Microstructure & Ablation Runner.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from config import VAlphaConfig, build_ablation_configs
from factors import FactorPanel, compose_entry_mask


@dataclass
class Lot:
    """Independent pyramid lot with its own T+2.5 settlement clock."""

    lot_num: int
    entry_date: pd.Timestamp
    entry_bar_idx: int
    shares: int
    raw_entry_price: float
    exec_entry_price: float
    entry_atr: float
    entry_fee_vnd: float
    pending_forced_exit: bool = False
    forced_exit_reason: str = ""


@dataclass
class Position:
    """Open multi-lot position with monotonic ratcheting stop-loss state."""

    ticker: str
    ticker_idx: int
    lots: list[Lot] = field(default_factory=list)
    lot1_shares: int = 0
    lot1_atr: float = 0.0
    highest_high: float = 0.0
    prior_lot_highest_high: float = 0.0
    sl_active: float = 0.0
    current_phase: int = 1
    breakeven_locked: bool = False

    @property
    def total_shares(self) -> int:
        return sum(lot.shares for lot in self.lots)

    @property
    def weighted_avg_cost(self) -> float:
        tot = self.total_shares
        if tot <= 0:
            return 0.0
        return sum(lot.shares * lot.exec_entry_price for lot in self.lots) / tot


@dataclass
class TickerAuditSummary:
    """Per-ticker summary powering the Tab 3 30-Ticker VN30 Accordion Audit."""

    ticker: str
    trade_count: int
    win_rate: float
    net_pnl_pct: float
    latest_status: str
    tier1_days: int
    tier2_days: int
    tier3_days: int
    trades_df: pd.DataFrame


@dataclass
class BacktestResult:
    """Full portfolio simulation outputs consumed by the Streamlit Quant Terminal."""

    kpis: dict[str, float]
    equity_df: pd.DataFrame
    trades_df: pd.DataFrame
    active_positions_df: pd.DataFrame
    radar_df: pd.DataFrame
    funnel_counts: dict[str, int]
    ticker_audit: dict[str, TickerAuditSummary]
    start_date: pd.Timestamp
    end_date: pd.Timestamp


def _resolve_date_bounds(
    factors: FactorPanel,
    cfg: VAlphaConfig,
) -> tuple[int, int]:
    """Determines [start_idx, end_idx] skipping warmup bars when backtest_start is None."""
    dates = pd.DatetimeIndex(factors.dates)
    n = len(dates)
    if n == 0:
        raise ValueError("FactorPanel contains zero dates.")

    # First bar where at least one ticker has completed SMA50(ATR14) warmup
    atr_sma = factors.arrays["sma50_atr14"]
    valid_rows = np.flatnonzero(np.any(np.isfinite(atr_sma), axis=1))
    warmup_idx = int(valid_rows[0]) if len(valid_rows) > 0 else 0

    if cfg.backtest_start:
        start_ts = pd.Timestamp(cfg.backtest_start)
        start_idx = int(dates.searchsorted(start_ts, side="left"))
        start_idx = max(start_idx, warmup_idx)
    else:
        start_idx = warmup_idx

    if cfg.backtest_end:
        end_ts = pd.Timestamp(cfg.backtest_end)
        end_idx = int(dates.searchsorted(end_ts, side="right")) - 1
    else:
        end_idx = n - 1

    start_idx = min(max(start_idx, 0), n - 1)
    end_idx = min(max(end_idx, start_idx), n - 1)
    return start_idx, end_idx


def _is_buy_blocked(
    d: int,
    j: int,
    px: float,
    high_arr: np.ndarray,
    low_arr: np.ndarray,
    close_arr: np.ndarray,
    prev_close_arr: np.ndarray,
    vol_arr: np.ndarray,
    lock_thresh: float,
) -> bool:
    """Blocks buys on missing prices, zero-volume halts, or locked HOSE ceiling."""
    if not np.isfinite(px) or px <= 0.0:
        return True
    v = vol_arr[d, j]
    if not np.isfinite(v) or v <= 0.0:
        return True
    h, lo, c, pc = high_arr[d, j], low_arr[d, j], close_arr[d, j], prev_close_arr[d, j]
    if np.isfinite(h) and np.isfinite(lo) and np.isfinite(c) and np.isfinite(pc) and pc > 0.0:
        if h == lo and (c / pc - 1.0) >= lock_thresh:
            return True
    return False


def _is_sell_blocked(
    d: int,
    j: int,
    px: float,
    high_arr: np.ndarray,
    low_arr: np.ndarray,
    close_arr: np.ndarray,
    prev_close_arr: np.ndarray,
    vol_arr: np.ndarray,
    lock_thresh: float,
) -> bool:
    """Defers sells on missing prices, zero-volume halts, or locked HOSE floor."""
    if not np.isfinite(px) or px <= 0.0:
        return True
    v = vol_arr[d, j]
    if not np.isfinite(v) or v <= 0.0:
        return True
    h, lo, c, pc = high_arr[d, j], low_arr[d, j], close_arr[d, j], prev_close_arr[d, j]
    if np.isfinite(h) and np.isfinite(lo) and np.isfinite(c) and np.isfinite(pc) and pc > 0.0:
        if h == lo and (c / pc - 1.0) <= -lock_thresh:
            return True
    return False


def _round_down_lot(shares_float: float, lot_size: int) -> int:
    if not np.isfinite(shares_float) or shares_float < lot_size:
        return 0
    return int(shares_float // lot_size) * lot_size


def _compute_lot1_shares(
    nav: float,
    cash: float,
    raw_px: float,
    atr: float,
    cfg: VAlphaConfig,
) -> tuple[int, float]:
    """Sizes Lot 1 per Master Spec: min(Max_Pos * NAV, Risk * NAV / (M0 * ATR / Close))."""
    if not (np.isfinite(raw_px) and raw_px > 0.0 and np.isfinite(atr) and atr > 0.0):
        return 0, 0.0
    exec_buy_px = raw_px * (1.0 + cfg.slippage_pct)
    stop_dist_pct = (cfg.m_phase1 * atr) / raw_px
    if stop_dist_pct <= 0.0:
        return 0, exec_buy_px

    risk_budget_alloc = (cfg.risk_per_trade_pct * nav) / stop_dist_pct
    max_pos_alloc = cfg.max_position_pct * nav
    target_vnd = min(max_pos_alloc, risk_budget_alloc)
    affordable_vnd = cash / (1.0 + cfg.buy_fee_pct)
    effective_vnd = min(target_vnd, affordable_vnd)
    shares = _round_down_lot(effective_vnd / exec_buy_px, cfg.board_lot_size)
    return shares, exec_buy_px


def _sell_lot_record(
    ticker: str,
    lot: Lot,
    exit_date: pd.Timestamp,
    exit_bar_idx: int,
    raw_exit_px: float,
    reason: str,
    cfg: VAlphaConfig,
) -> tuple[dict[str, object], float]:
    """Executes a lot liquidation with slippage and sell fee+tax, returning (record, net_proceeds)."""
    exec_sell_px = raw_exit_px * (1.0 - cfg.slippage_pct)
    gross_proceeds = lot.shares * exec_sell_px
    sell_fee = gross_proceeds * cfg.sell_fee_pct
    net_proceeds = gross_proceeds - sell_fee

    total_entry_cost = lot.shares * lot.exec_entry_price + lot.entry_fee_vnd
    gross_pnl_vnd = (raw_exit_px - lot.raw_entry_price) * lot.shares
    net_pnl_vnd = net_proceeds - total_entry_cost
    net_pnl_pct = (net_pnl_vnd / total_entry_cost) if total_entry_cost > 0.0 else 0.0

    initial_risk_vnd = lot.shares * cfg.m_phase1 * lot.entry_atr
    r_multiple = (net_pnl_vnd / initial_risk_vnd) if initial_risk_vnd > 0.0 else 0.0

    rec: dict[str, object] = {
        "Ticker": ticker,
        "Entry Date": lot.entry_date,
        "Lot #": lot.lot_num,
        "Shares": lot.shares,
        "Entry Price": lot.exec_entry_price,
        "Exit Date": exit_date,
        "Exit Price": exec_sell_px,
        "Days": max(0, exit_bar_idx - lot.entry_bar_idx),
        "Exit Reason": reason,
        "Entry Cost VND": total_entry_cost,
        "Gross PnL VND": gross_pnl_vnd,
        "Net PnL VND": net_pnl_vnd,
        "Net PnL %": net_pnl_pct * 100.0,
        "R Multiple": r_multiple,
        "Status": "CLOSED",
    }
    return rec, net_proceeds


def _determine_sl_reason(pos: Position, cfg: VAlphaConfig) -> str:
    if pos.current_phase == 4 and cfg.use_phase4_tightening:
        return f"Phase 4 Tightened SL ({pos.sl_active:,.0f})"
    if pos.breakeven_locked and cfg.use_fast_breakeven and pos.sl_active <= pos.weighted_avg_cost * cfg.breakeven_buffer_mult * 1.002:
        return f"Fast Breakeven SL ({pos.sl_active:,.0f})"
    if pos.sl_active > pos.lots[0].raw_entry_price - cfg.m_phase1 * pos.lot1_atr + 1e-6:
        return f"Ratchet Trailing SL ({pos.sl_active:,.0f})"
    return f"Initial SL ({pos.sl_active:,.0f})"


def run_backtest(factors: FactorPanel, cfg: VAlphaConfig) -> BacktestResult:
    """Runs the event-driven V-ALPHA portfolio simulation over the VN30 panel."""
    cfg.validate()
    start_idx, end_idx = _resolve_date_bounds(factors, cfg)

    dates = pd.DatetimeIndex(factors.dates)
    tickers = factors.tickers
    n_tickers = len(tickers)

    open_arr = factors.arrays["open"]
    high_arr = factors.arrays["high"]
    low_arr = factors.arrays["low"]
    close_arr = factors.arrays["close"]
    prev_close_arr = factors.arrays["prev_close"]
    vol_arr = factors.arrays["volume"]
    atr_arr = factors.arrays["atr_14"]
    sma20_vol_prev_arr = factors.arrays["sma20_vol_prev"]
    rs_score_arr = factors.arrays["rs_score"]
    zscore_arr = factors.arrays["z_score_20"]
    bearish_div_arr = factors.arrays["bearish_rsi_div"]

    entry_mask = compose_entry_mask(factors, cfg)

    cash: float = float(cfg.initial_capital_vnd)
    positions: dict[int, Position] = {}  # ticker_idx -> Position
    closed_records: list[dict[str, object]] = []

    # Pending queues used ONLY in NEXT_OPEN mode (signals from bar d-1 filled at Open[d])
    pending_sl_exits: dict[int, str] = {}
    pending_pyramids: list[tuple[int, int]] = []  # (ticker_idx, target_shares)
    pending_buys: list[tuple[float, str, int, float]] = []  # (-rs_score, ticker, j, signal_atr)

    # Daily mark-to-market tracking
    n_sim = end_idx - start_idx + 1
    nav_series = np.empty(n_sim, dtype=np.float64)
    cash_series = np.empty(n_sim, dtype=np.float64)
    open_cnt_series = np.empty(n_sim, dtype=np.int32)
    last_known_price = np.full(n_tickers, np.nan, dtype=np.float64)

    def current_nav(d: int) -> float:
        mtm = 0.0
        for j, pos in positions.items():
            px = close_arr[d, j]
            if not np.isfinite(px):
                px = last_known_price[j]
            if np.isfinite(px):
                mtm += pos.total_shares * px
        return cash + mtm

    def open_nav(d: int) -> float:
        mtm = 0.0
        for j, pos in positions.items():
            px = open_arr[d, j]
            if not np.isfinite(px):
                px = last_known_price[j]
            if np.isfinite(px):
                mtm += pos.total_shares * px
        return cash + mtm

    for step, d in enumerate(range(start_idx, end_idx + 1)):
        dt = dates[d]

        # Update last known valid closes for safe MTM on halted/missing bars
        valid_c = np.isfinite(close_arr[d])
        last_known_price[valid_c] = close_arr[d, valid_c]

        # =====================================================================
        # PHASE A (NEXT_OPEN MODE ONLY): EXECUTE ORDERS QUEUED AT CLOSE OF d-1
        # =====================================================================
        if cfg.execution_mode == "NEXT_OPEN":
            # A1. Forced T+2.5 & queued SL exits at Open[d]
            for j in list(positions.keys()):
                pos = positions[j]
                px_open = open_arr[d, j]
                sell_blocked = _is_sell_blocked(
                    d, j, px_open, high_arr, low_arr, close_arr, prev_close_arr, vol_arr, cfg.hose_limit_lock_threshold
                )
                queued_reason = pending_sl_exits.pop(j, None)
                remaining: list[Lot] = []
                for lot in pos.lots:
                    if queued_reason and not lot.pending_forced_exit:
                        lot.pending_forced_exit = True
                        lot.forced_exit_reason = queued_reason
                    if lot.pending_forced_exit:
                        settled = (d - lot.entry_bar_idx) >= cfg.settlement_days
                        if settled and not sell_blocked:
                            rec, proceeds = _sell_lot_record(
                                pos.ticker, lot, dt, d, px_open, lot.forced_exit_reason, cfg
                            )
                            closed_records.append(rec)
                            cash += proceeds
                        else:
                            remaining.append(lot)
                    else:
                        remaining.append(lot)
                pos.lots = remaining
                if not pos.lots:
                    del positions[j]

            # A2. Queued pyramids at Open[d]
            for j, target_shares in pending_pyramids:
                pos = positions.get(j)
                if pos is None or len(pos.lots) >= 3 or any(l.pending_forced_exit for l in pos.lots):
                    continue
                px_open = open_arr[d, j]
                if _is_buy_blocked(
                    d, j, px_open, high_arr, low_arr, close_arr, prev_close_arr, vol_arr, cfg.hose_limit_lock_threshold
                ):
                    continue
                exec_buy_px = px_open * (1.0 + cfg.slippage_pct)
                new_tot_sh = pos.total_shares + target_shares
                new_wac = (
                    sum(l.shares * l.exec_entry_price for l in pos.lots) + target_shares * exec_buy_px
                ) / new_tot_sh
                cost = target_shares * exec_buy_px * (1.0 + cfg.buy_fee_pct)
                if pos.sl_active > new_wac and cash >= cost and target_shares >= cfg.board_lot_size:
                    fee = target_shares * exec_buy_px * cfg.buy_fee_pct
                    cash -= cost
                    atr_ref = atr_arr[d - 1, j] if d > 0 and np.isfinite(atr_arr[d - 1, j]) else pos.lot1_atr
                    pos.lots.append(
                        Lot(
                            lot_num=len(pos.lots) + 1,
                            entry_date=dt,
                            entry_bar_idx=d,
                            shares=target_shares,
                            raw_entry_price=px_open,
                            exec_entry_price=exec_buy_px,
                            entry_atr=float(atr_ref),
                            entry_fee_vnd=fee,
                        )
                    )
                    pos.prior_lot_highest_high = high_arr[d, j] if np.isfinite(high_arr[d, j]) else px_open
            pending_pyramids.clear()

            # A3. Queued Lot 1 buys at Open[d] (already RS-sorted)
            for _neg_rs, ticker, j, signal_atr in pending_buys:
                if len(positions) >= cfg.max_concurrent_positions:
                    break
                if j in positions:
                    continue
                px_open = open_arr[d, j]
                if _is_buy_blocked(
                    d, j, px_open, high_arr, low_arr, close_arr, prev_close_arr, vol_arr, cfg.hose_limit_lock_threshold
                ):
                    continue
                nav_now = open_nav(d)
                shares, exec_buy_px = _compute_lot1_shares(nav_now, cash, px_open, signal_atr, cfg)
                if shares >= cfg.board_lot_size:
                    fee = shares * exec_buy_px * cfg.buy_fee_pct
                    cost = shares * exec_buy_px + fee
                    if cash >= cost:
                        cash -= cost
                        hi_init = high_arr[d, j] if np.isfinite(high_arr[d, j]) else px_open
                        sl0 = px_open - cfg.m_phase1 * signal_atr
                        positions[j] = Position(
                            ticker=ticker,
                            ticker_idx=j,
                            lots=[
                                Lot(
                                    lot_num=1,
                                    entry_date=dt,
                                    entry_bar_idx=d,
                                    shares=shares,
                                    raw_entry_price=px_open,
                                    exec_entry_price=exec_buy_px,
                                    entry_atr=signal_atr,
                                    entry_fee_vnd=fee,
                                )
                            ],
                            lot1_shares=shares,
                            lot1_atr=signal_atr,
                            highest_high=float(hi_init),
                            prior_lot_highest_high=float(hi_init),
                            sl_active=float(sl0),
                            current_phase=1,
                            breakeven_locked=False,
                        )
            pending_buys.clear()

        # =====================================================================
        # PHASE B: MANAGE EXISTING POSITIONS AT CLOSE OF BAR d
        # =====================================================================
        for j in list(positions.keys()):
            pos = positions[j]
            c_d = close_arr[d, j]
            h_d = high_arr[d, j]
            atr_d = atr_arr[d, j]

            # B1. In ATC_CLOSE mode, liquidate previously flagged forced-exit lots clearing T+2.5 today
            if cfg.execution_mode == "ATC_CLOSE":
                sell_blocked = _is_sell_blocked(
                    d, j, c_d, high_arr, low_arr, close_arr, prev_close_arr, vol_arr, cfg.hose_limit_lock_threshold
                )
                remaining: list[Lot] = []
                for lot in pos.lots:
                    if lot.pending_forced_exit:
                        settled = (d - lot.entry_bar_idx) >= cfg.settlement_days
                        if settled and not sell_blocked:
                            rec, proceeds = _sell_lot_record(
                                pos.ticker,
                                lot,
                                dt,
                                d,
                                c_d,
                                f"{lot.forced_exit_reason} [T+2.5 Forced]",
                                cfg,
                            )
                            closed_records.append(rec)
                            cash += proceeds
                        else:
                            remaining.append(lot)
                    else:
                        remaining.append(lot)
                pos.lots = remaining
                if not pos.lots:
                    del positions[j]
                    continue

            if not (np.isfinite(c_d) and np.isfinite(h_d) and np.isfinite(atr_d) and atr_d > 0.0):
                continue

            # Save causal Prior_Lot_Highest_High through bar d-1 BEFORE updating with High[d]
            prior_lot_hh_causal = pos.prior_lot_highest_high

            # Update highest high
            if h_d > pos.highest_high:
                pos.highest_high = float(h_d)

            # Determine active Phase (1-4) and dynamic multiplier M_t
            wac = pos.weighted_avg_cost
            is_phase4 = cfg.use_phase4_tightening and (
                (np.isfinite(zscore_arr[d, j]) and zscore_arr[d, j] > cfg.zscore_max)
                or bool(bearish_div_arr[d, j])
            )

            if cfg.use_fast_breakeven and not pos.breakeven_locked:
                if (c_d - wac) >= (cfg.breakeven_trigger_atr * pos.lot1_atr):
                    pos.breakeven_locked = True

            if is_phase4:
                pos.current_phase = 4
                m_t = cfg.m_phase4
            elif len(pos.lots) >= 2:
                pos.current_phase = 3
                m_t = cfg.m_phase3
            elif pos.breakeven_locked:
                pos.current_phase = 2
                m_t = cfg.m_phase2
            else:
                pos.current_phase = 1
                m_t = cfg.m_phase1

            # One-Way Monotonic Ratchet Stop-Loss
            sl_calc = pos.highest_high - m_t * atr_d
            if pos.breakeven_locked and cfg.use_fast_breakeven:
                sl_calc = max(sl_calc, wac * cfg.breakeven_buffer_mult)
            pos.sl_active = max(pos.sl_active, float(sl_calc))

            # B2. Close-Price Stop-Loss Breach Check
            if c_d < pos.sl_active:
                reason = _determine_sl_reason(pos, cfg)
                if cfg.execution_mode == "ATC_CLOSE":
                    sell_blocked = _is_sell_blocked(
                        d, j, c_d, high_arr, low_arr, close_arr, prev_close_arr, vol_arr, cfg.hose_limit_lock_threshold
                    )
                    remaining = []
                    for lot in pos.lots:
                        settled = (d - lot.entry_bar_idx) >= cfg.settlement_days
                        if settled and not sell_blocked:
                            rec, proceeds = _sell_lot_record(pos.ticker, lot, dt, d, c_d, reason, cfg)
                            closed_records.append(rec)
                            cash += proceeds
                        else:
                            lot.pending_forced_exit = True
                            if not lot.forced_exit_reason:
                                lot.forced_exit_reason = reason
                            remaining.append(lot)
                    pos.lots = remaining
                    if not pos.lots:
                        del positions[j]
                else:
                    pending_sl_exits[j] = reason
                continue

            # B3. Phase 3 Asymmetric Pyramiding (100% / 50% / 25%)
            if (
                cfg.use_pyramiding
                and len(pos.lots) < 3
                and not any(l.pending_forced_exit for l in pos.lots)
            ):
                ratio = cfg.pyramid_lot2_ratio if len(pos.lots) == 1 else cfg.pyramid_lot3_ratio
                target_shares = _round_down_lot(pos.lot1_shares * ratio, cfg.board_lot_size)
                vol_ma_prev = sma20_vol_prev_arr[d, j]
                cont_price = c_d > (prior_lot_hh_causal + cfg.pyramid_atr_buffer * atr_d)
                cont_vol = np.isfinite(vol_ma_prev) and vol_ma_prev > 0.0 and vol_arr[d, j] >= (cfg.pyramid_vol_mult * vol_ma_prev)

                if target_shares >= cfg.board_lot_size and cont_price and cont_vol:
                    if cfg.execution_mode == "ATC_CLOSE":
                        if not _is_buy_blocked(
                            d, j, c_d, high_arr, low_arr, close_arr, prev_close_arr, vol_arr, cfg.hose_limit_lock_threshold
                        ):
                            exec_buy_px = c_d * (1.0 + cfg.slippage_pct)
                            new_tot_sh = pos.total_shares + target_shares
                            new_wac = (
                                sum(l.shares * l.exec_entry_price for l in pos.lots)
                                + target_shares * exec_buy_px
                            ) / new_tot_sh
                            fee = target_shares * exec_buy_px * cfg.buy_fee_pct
                            cost = target_shares * exec_buy_px + fee
                            if pos.sl_active > new_wac and cash >= cost:
                                cash -= cost
                                pos.lots.append(
                                    Lot(
                                        lot_num=len(pos.lots) + 1,
                                        entry_date=dt,
                                        entry_bar_idx=d,
                                        shares=target_shares,
                                        raw_entry_price=float(c_d),
                                        exec_entry_price=exec_buy_px,
                                        entry_atr=float(atr_d),
                                        entry_fee_vnd=fee,
                                    )
                                )
                                pos.prior_lot_highest_high = float(h_d)
                                pos.current_phase = 3
                                continue
                    else:
                        # Queue for Open[d+1]; re-verified against Open[d+1] WAC and cash
                        exec_est = c_d * (1.0 + cfg.slippage_pct)
                        new_wac_est = (
                            sum(l.shares * l.exec_entry_price for l in pos.lots) + target_shares * exec_est
                        ) / (pos.total_shares + target_shares)
                        if pos.sl_active > new_wac_est:
                            pending_pyramids.append((j, target_shares))

            # Update prior_lot_highest_high after checking causal continuation
            if h_d > pos.prior_lot_highest_high:
                pos.prior_lot_highest_high = float(h_d)

        # =====================================================================
        # PHASE C: NEW LOT 1 BUY SIGNALS (DESCENDING RS_SCORE TIE-BREAKER)
        # =====================================================================
        triggered_cols = np.flatnonzero(entry_mask[d])
        if len(triggered_cols) > 0:
            candidates: list[tuple[float, str, int, float]] = []
            for j in triggered_cols:
                j_int = int(j)
                if j_int in positions:
                    continue
                atr_d = atr_arr[d, j_int]
                if not (np.isfinite(atr_d) and atr_d > 0.0):
                    continue
                rs_val = rs_score_arr[d, j_int]
                rs_key = -float(rs_val) if np.isfinite(rs_val) else float("inf")
                candidates.append((rs_key, tickers[j_int], j_int, float(atr_d)))

            candidates.sort(key=lambda item: (item[0], item[1]))

            if cfg.execution_mode == "ATC_CLOSE":
                for _neg_rs, ticker, j_int, atr_d in candidates:
                    if len(positions) >= cfg.max_concurrent_positions:
                        break
                    c_d = close_arr[d, j_int]
                    if _is_buy_blocked(
                        d, j_int, c_d, high_arr, low_arr, close_arr, prev_close_arr, vol_arr, cfg.hose_limit_lock_threshold
                    ):
                        continue
                    nav_now = current_nav(d)
                    shares, exec_buy_px = _compute_lot1_shares(nav_now, cash, c_d, atr_d, cfg)
                    if shares >= cfg.board_lot_size:
                        fee = shares * exec_buy_px * cfg.buy_fee_pct
                        cost = shares * exec_buy_px + fee
                        if cash >= cost:
                            cash -= cost
                            hi_init = high_arr[d, j_int] if np.isfinite(high_arr[d, j_int]) else c_d
                            sl0 = c_d - cfg.m_phase1 * atr_d
                            positions[j_int] = Position(
                                ticker=ticker,
                                ticker_idx=j_int,
                                lots=[
                                    Lot(
                                        lot_num=1,
                                        entry_date=dt,
                                        entry_bar_idx=d,
                                        shares=shares,
                                        raw_entry_price=float(c_d),
                                        exec_entry_price=exec_buy_px,
                                        entry_atr=atr_d,
                                        entry_fee_vnd=fee,
                                    )
                                ],
                                lot1_shares=shares,
                                lot1_atr=atr_d,
                                highest_high=float(hi_init),
                                prior_lot_highest_high=float(hi_init),
                                sl_active=float(sl0),
                                current_phase=1,
                                breakeven_locked=False,
                            )
            else:
                pending_buys = candidates

        # =====================================================================
        # PHASE D: DAILY MARK-TO-MARKET RECORDING
        # =====================================================================
        nav_series[step] = current_nav(d)
        cash_series[step] = cash
        open_cnt_series[step] = len(positions)

    # =========================================================================
    # BUILD EQUITY CURVE, DRAWDOWN & KPI SUITE
    # =========================================================================
    sim_dates = dates[start_idx : end_idx + 1]
    vn30_slice = factors.vn30_close[start_idx : end_idx + 1]
    vn30_base = vn30_slice[0] if (len(vn30_slice) > 0 and np.isfinite(vn30_slice[0]) and vn30_slice[0] > 0.0) else 1.0
    vn30_norm = (vn30_slice / vn30_base) * cfg.initial_capital_vnd

    peak_nav = np.maximum.accumulate(nav_series)
    dd_pct = ((nav_series / peak_nav) - 1.0) * 100.0

    equity_df = pd.DataFrame(
        {
            "Portfolio": nav_series,
            "VN30 Benchmark": vn30_norm,
            "Drawdown %": dd_pct,
            "Cash": cash_series,
            "Open Positions": open_cnt_series,
        },
        index=sim_dates,
    )
    equity_df.index.name = "Date"

    trades_df = pd.DataFrame(closed_records)
    if trades_df.empty:
        trades_df = pd.DataFrame(
            columns=[
                "Ticker", "Entry Date", "Lot #", "Shares", "Entry Price",
                "Exit Date", "Exit Price", "Days", "Exit Reason",
                "Entry Cost VND", "Gross PnL VND", "Net PnL VND",
                "Net PnL %", "R Multiple", "Status",
            ]
        )

    final_nav = float(nav_series[-1])
    net_profit_pct = ((final_nav / cfg.initial_capital_vnd) - 1.0) * 100.0

    cal_days = max(1, (sim_dates[-1] - sim_dates[0]).days)
    years = cal_days / 365.25
    cagr_pct = (((final_nav / cfg.initial_capital_vnd) ** (1.0 / years)) - 1.0) * 100.0 if final_nav > 0 else -100.0

    n_closed = len(trades_df)
    if n_closed > 0:
        pnl_vnd = trades_df["Net PnL VND"]
        gross_win = float(pnl_vnd[pnl_vnd > 0.0].sum())
        gross_loss = float(abs(pnl_vnd[pnl_vnd <= 0.0].sum()))
        profit_factor = (gross_win / gross_loss) if gross_loss > 0.0 else (float("inf") if gross_win > 0.0 else 0.0)
        win_rate_pct = float((pnl_vnd > 0.0).mean() * 100.0)
        expectancy_r = float(trades_df["R Multiple"].mean())
    else:
        profit_factor = 0.0
        win_rate_pct = 0.0
        expectancy_r = 0.0

    max_dd_pct = float(dd_pct.min()) if len(dd_pct) > 0 else 0.0
    daily_rets = pd.Series(nav_series).pct_change().dropna()
    ret_std = float(daily_rets.std(ddof=1)) if len(daily_rets) > 1 else 0.0
    sharpe = float((daily_rets.mean() / ret_std) * np.sqrt(252.0)) if ret_std > 0.0 else 0.0

    kpis: dict[str, float] = {
        "net_profit_pct": net_profit_pct,
        "cagr_pct": cagr_pct,
        "profit_factor": profit_factor,
        "win_rate_pct": win_rate_pct,
        "expectancy_r": expectancy_r,
        "max_drawdown_pct": max_dd_pct,
        "sharpe_ratio": sharpe,
        "closed_trades": float(n_closed),
        "final_nav_vnd": final_nav,
        "open_positions": float(len(positions)),
    }

    # =========================================================================
    # ACTIVE MULTI-LOT POSITIONS TABLE
    # =========================================================================
    active_rows: list[dict[str, object]] = []
    for j, pos in sorted(positions.items(), key=lambda kv: kv[1].ticker):
        px = close_arr[end_idx, j]
        if not np.isfinite(px):
            px = last_known_price[j]
        wac = pos.weighted_avg_cost
        tradable_sh = sum(l.shares for l in pos.lots if (end_idx - l.entry_bar_idx) >= cfg.settlement_days)
        locked_sh = pos.total_shares - tradable_sh
        lot_str = " / ".join(f"L{l.lot_num}:{l.shares:,}" for l in pos.lots)
        unreal_pct = ((px - wac) / wac * 100.0) if (wac > 0.0 and np.isfinite(px)) else 0.0
        active_rows.append(
            {
                "Ticker": pos.ticker,
                "Lots": lot_str,
                "Total Shares": pos.total_shares,
                "Tradable (T+2.5)": tradable_sh,
                "Locked (<T+2.5)": locked_sh,
                "Weighted Avg Cost": wac,
                "Last Close": px,
                "Highest High": pos.highest_high,
                "Active SL": pos.sl_active,
                "Phase": f"Phase {pos.current_phase}",
                "Unrealized PnL %": unreal_pct,
            }
        )
    active_positions_df = pd.DataFrame(active_rows)

    # =========================================================================
    # EOD VN30 CROSS-SECTIONAL RADAR & FUNNEL (LATEST BAR end_idx)
    # =========================================================================
    radar_rows: list[dict[str, object]] = []
    status_by_ticker: dict[str, str] = {}
    t1_arr = factors.arrays["tier1_pass"]
    t2_arr = factors.arrays["tier2_pass"]
    sq_arr = factors.arrays["squeeze_on"]
    vcp_arr = factors.arrays["vcp_on"]
    liq_arr = factors.arrays["liq_20d_vnd"]
    rank_arr = factors.arrays["vn30_rank"]
    er_arr = factors.arrays["er_10"]
    chop_arr = factors.arrays["chop_14"]
    liq_ok_arr = factors.arrays["liquid_ok"]

    for j, ticker in enumerate(tickers):
        c_last = close_arr[end_idx, j]
        atr_last = atr_arr[end_idx, j]
        liq_b = liq_arr[end_idx, j] / 1e9 if np.isfinite(liq_arr[end_idx, j]) else np.nan
        rs_val = rs_score_arr[end_idx, j]
        rk_val = rank_arr[end_idx, j]
        er_val = er_arr[end_idx, j]
        chop_val = chop_arr[end_idx, j]
        sq_flag = bool(sq_arr[end_idx, j])
        vcp_flag = bool(vcp_arr[end_idx, j])
        t1_flag = bool(t1_arr[end_idx, j])
        t2_flag = bool(t2_arr[end_idx, j])
        buy_flag = bool(entry_mask[end_idx, j])

        if sq_flag and vcp_flag:
            setup_lbl = "SQUEEZE + VCP"
        elif sq_flag:
            setup_lbl = "SQUEEZE"
        elif vcp_flag:
            setup_lbl = "VCP"
        else:
            setup_lbl = "—"

        if buy_flag:
            status = "BUY"
        elif bool(liq_ok_arr[end_idx, j]) and (t1_flag or t2_flag or sq_flag or vcp_flag):
            status = "WATCH"
        else:
            status = "BLOCKED"
        status_by_ticker[ticker] = status

        init_sl = (c_last - cfg.m_phase1 * atr_last) if (np.isfinite(c_last) and np.isfinite(atr_last)) else np.nan
        sug_shares, _ = _compute_lot1_shares(final_nav, final_nav, c_last, atr_last, cfg)

        radar_rows.append(
            {
                "Ticker": ticker,
                "Close": c_last,
                "20D Liq (B VND)": liq_b,
                "RS_Score": rs_val,
                "VN30 Rank": rk_val,
                "ER(10)": er_val,
                "CHOP(14)": chop_val,
                "Squeeze/VCP": setup_lbl,
                "Status": status,
                "Initial SL": init_sl,
                "Suggested Shares (100-lot)": sug_shares,
            }
        )

    radar_df = pd.DataFrame(radar_rows).sort_values(
        by=["Status", "VN30 Rank", "RS_Score"],
        ascending=[True, True, False],
        na_position="last",
    ).reset_index(drop=True)

    funnel_counts: dict[str, int] = {
        "universe": n_tickers,
        "tier1_passed": int(t1_arr[end_idx].sum()),
        "top5_rs": int(t2_arr[end_idx].sum()),
        "squeeze_vcp_ready": int((sq_arr[end_idx] | vcp_arr[end_idx]).sum()),
        "buy_trigger": int(entry_mask[end_idx].sum()),
    }

    # =========================================================================
    # 30-TICKER VN30 ACCORDION AUDIT DIAGNOSTICS
    # =========================================================================
    ticker_audit: dict[str, TickerAuditSummary] = {}
    t3_arr = factors.arrays["tier3_trigger"]
    for j, ticker in enumerate(tickers):
        t_trades = trades_df[trades_df["Ticker"] == ticker].copy() if not trades_df.empty else trades_df.copy()
        cnt = len(t_trades)
        if cnt > 0:
            wr = float((t_trades["Net PnL VND"] > 0.0).mean() * 100.0)
            tot_cost = float(t_trades["Entry Cost VND"].sum())
            tot_pnl = float(t_trades["Net PnL VND"].sum())
            net_pct = (tot_pnl / tot_cost * 100.0) if tot_cost > 0.0 else 0.0
        else:
            wr = 0.0
            net_pct = 0.0

        ticker_audit[ticker] = TickerAuditSummary(
            ticker=ticker,
            trade_count=cnt,
            win_rate=wr,
            net_pnl_pct=net_pct,
            latest_status=status_by_ticker.get(ticker, "BLOCKED"),
            tier1_days=int(t1_arr[start_idx : end_idx + 1, j].sum()),
            tier2_days=int(t2_arr[start_idx : end_idx + 1, j].sum()),
            tier3_days=int(t3_arr[start_idx : end_idx + 1, j].sum()),
            trades_df=t_trades,
        )

    return BacktestResult(
        kpis=kpis,
        equity_df=equity_df,
        trades_df=trades_df,
        active_positions_df=active_positions_df,
        radar_df=radar_df,
        funnel_counts=funnel_counts,
        ticker_audit=ticker_audit,
        start_date=sim_dates[0],
        end_date=sim_dates[-1],
    )


def run_ablation_study(
    factors: FactorPanel,
    base_cfg: VAlphaConfig,
) -> pd.DataFrame:
    """Executes all 4 cumulative ablation stages and returns a comparison DataFrame."""
    rows: list[dict[str, object]] = []
    for stage_name, stage_cfg in build_ablation_configs(base_cfg):
        res = run_backtest(factors, stage_cfg)
        k = res.kpis
        rows.append(
            {
                "Stage": stage_name,
                "Net Profit %": k["net_profit_pct"],
                "CAGR %": k["cagr_pct"],
                "Profit Factor": k["profit_factor"],
                "Win Rate %": k["win_rate_pct"],
                "Expectancy (R)": k["expectancy_r"],
                "Max Drawdown %": k["max_drawdown_pct"],
                "Sharpe Ratio": k["sharpe_ratio"],
                "Closed Trades": int(k["closed_trades"]),
            }
        )
    return pd.DataFrame(rows)
