# =============================================================================
# QUANTITATIVE TRADING DASHBOARD v4.0  (Patch 4.00: Pure Trend Follow)
# Indicator suite : HMA20 · HMA50 · Vol_MA20 · ATR_14
# Entry           : Close > HMA20 > HMA50  +  Volume surge
# Exit Layer 1    : Initial ATR-based Stop-Loss (bar low hits SL)
# Exit Layer 2    : Ratcheting ATR Trailing Stop (Highest_High − ATR×mult)
#                   → ONLY moves UP, never retreats
# Exit Layer 3    : Hard breakdown  Close < HMA50
# =============================================================================
import os
import sys
sys.stdout.reconfigure(encoding="utf-8")

import zlib
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go

try:
    import vnstock
    from vnstock import Market
    from vnstock.errors import VnstockError
    VNSTOCK_AVAILABLE = True
except ImportError:
    vnstock = None  # type: ignore[assignment]
    Market = None  # type: ignore[assignment]
    VnstockError = Exception  # type: ignore[assignment,misc]
    VNSTOCK_AVAILABLE = False

# ==========================================
# CENTRALIZED DATA SOURCE CONFIG (Gen 6)
# ==========================================
# Centralized Open API source declaration (override with VNSTOCK_SOURCE env var).
VNSTOCK_SOURCE: str = os.environ.get("VNSTOCK_SOURCE", "dnse").strip()
_SOURCE_CONFIGURED = False


def configure_vnstock_source(source: str | None = None) -> str:
    """Configures the single process-wide vnstock Generation 6 data source."""
    global _SOURCE_CONFIGURED
    chosen = (source if source is not None else VNSTOCK_SOURCE).strip()
    if VNSTOCK_AVAILABLE and chosen and not _SOURCE_CONFIGURED:
        vnstock.sources.use(chosen)
        _SOURCE_CONFIGURED = True
    return chosen


# ==========================================
# MODULE 1: DATA INGESTION (Cached)
# ==========================================
def _generate_sample_data(symbol: str, start: str, end: str) -> pd.DataFrame:
    """Fallback synthetic data generator if vnstock fails."""
    rng = np.random.default_rng(zlib.crc32(symbol.encode()))
    start_ts, end_ts = pd.Timestamp(start), pd.Timestamp(end)
    if end_ts <= start_ts:
        end_ts = start_ts + pd.Timedelta(days=30)

    idx = pd.bdate_range(start_ts, end_ts)
    n = len(idx)
    if n == 0:
        idx = pd.bdate_range(end_ts - pd.Timedelta(days=90), end_ts)
        n = len(idx)

    base_price = rng.uniform(20, 100)
    drift = rng.normal(0.0002, 0.0001)
    shocks = rng.normal(drift, 0.015, n)
    close = base_price * np.cumprod(1 + shocks)

    open_ = np.empty(n)
    open_[0] = base_price
    open_[1:] = close[:-1]
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.006, n)))
    low  = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.006, n)))
    volume = rng.integers(100_000, 2_000_000, n)

    df = pd.DataFrame(
        {"open": open_, "high": high, "low": low, "close": close, "volume": volume},
        index=idx,
    )
    df.index.name = "time"
    return df


def fetch_historical_data(symbol: str, start_date: str, end_date: str):
    """Fetches historical OHLCV data from vnstock Generation 6 (with synthetic fallback)."""
    if VNSTOCK_AVAILABLE:
        try:
            configure_vnstock_source()
            raw = Market().equity(symbol).ohlcv(
                start=start_date,
                end=end_date,
                interval="1D",
                compat="v5",
            )
            if raw is not None and len(raw) > 0:
                df = raw.copy()
                # Gen 6 returns Asia/Ho_Chi_Minh tz-aware timestamps; normalize to tz-naive midnight to match v4 & synthetic dates.
                t = pd.to_datetime(df["time"])
                if t.dt.tz is not None:
                    t = t.dt.tz_convert("Asia/Ho_Chi_Minh").dt.tz_localize(None)
                df["time"] = t.dt.normalize().dt.as_unit("ns")
                df = df.set_index("time").sort_index()
                df = df[~df.index.duplicated(keep="last")]
                df = df[["open", "high", "low", "close", "volume"]].astype(float)
                schema_changes = getattr(raw, "attrs", {}).get("schema_changes")
                if schema_changes:
                    df.attrs["schema_changes"] = schema_changes
                return df, True, None
            return _generate_sample_data(symbol, start_date, end_date), False, "vnstock returned no rows."
        except VnstockError as exc:
            code = getattr(exc, "code", None)
            action = getattr(exc, "action", None)
            detail = f"[{code}] {exc}" if code else str(exc)
            if action:
                detail = f"{detail} ({action})"
            return _generate_sample_data(symbol, start_date, end_date), False, f"Fetch failed: {detail}"
    return _generate_sample_data(symbol, start_date, end_date), False, "vnstock not installed."


# ==========================================
# MODULE 2: INDICATOR ENGINE
# ==========================================
def get_wma(series: pd.Series, period: int) -> pd.Series:
    """Weighted Moving Average."""
    weights = np.arange(1, period + 1)
    return series.rolling(period).apply(lambda x: np.dot(x, weights) / weights.sum(), raw=True)


def get_hma(series: pd.Series, period: int) -> pd.Series:
    """Hull Moving Average — HMA(n) = WMA(2·WMA(n/2) − WMA(n), √n)."""
    half    = int(period / 2)
    sq      = int(np.sqrt(period))
    raw_hma = (2 * get_wma(series, half)) - get_wma(series, period)
    return get_wma(raw_hma, sq)


def get_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    """Average True Range using Wilder's smoothing (EMA α = 1/period)."""
    prev_close = df['close'].shift(1)
    tr = pd.concat([
        df['high'] - df['low'],
        (df['high'] - prev_close).abs(),
        (df['low']  - prev_close).abs(),
    ], axis=1).max(axis=1)
    return tr.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()


def calculate_indicators(df: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Calculates the Patch 4.00 indicator suite: HMA20, HMA50, Vol_MA, ATR_14."""
    df = df.copy()

    # 1. Volume MA-20
    df['Vol_MA'] = df['volume'].rolling(window=params.get('vol_win', 20)).mean()

    # 2. Hull Moving Averages
    df['HMA20'] = get_hma(df['close'], 20)
    df['HMA50'] = get_hma(df['close'], 50)

    # 3. HMA Regime flag (convenience)
    df['Regime_Up']   = df['HMA20'] > df['HMA50']
    df['Regime_Down'] = df['HMA20'] <= df['HMA50']

    # 4. ATR-14 (Wilder smoothing)
    df['ATR'] = get_atr(df, period=params.get('atr_period', 14))

    return df.dropna()


# ==========================================
# MODULE 3: SIGNAL ENGINE + BACKTEST LOOP
# ==========================================
def generate_signals_and_backtest(df: pd.DataFrame, params: dict):
    """
    Patch 4.00 — Pure Trend Follow / Volatility Breakout.

    BUY : Close > HMA20  AND  HMA20 > HMA50  AND  Volume > vol_mult × Vol_MA
    EXIT (any one):
      Layer 1 — Initial SL  : bar_low  <= entry − init_atr_mult × ATR_at_entry
      Layer 2 — Trailing SL : bar_low  <= Highest_High − trail_atr_mult × ATR
                               (ratchet-only: trailing level NEVER retreats)
      Layer 3 — Hard break  : Close < HMA50 (trend fully broken)
    """
    T2_MIN_BARS   = 2      # VN T+2 settlement — cannot exit same bar as entry

    # ── Parameters ──────────────────────────────────────────────────
    vol_mult       = params.get('vol_mult',       1.2)
    init_atr_mult  = params.get('init_atr_mult',  2.0)
    trail_atr_mult = params.get('trail_atr_mult', 2.5)
    max_concurrent = params.get('max_concurrent', 3)

    # ── Vectorised buy signal ────────────────────────────────────────
    buy_trend  = (df['close'] > df['HMA20']) & (df['HMA20'] > df['HMA50'])
    buy_vol    = df['volume'] > (vol_mult * df['Vol_MA'])
    is_buy     = buy_trend & buy_vol

    vol_ratio = (df['volume'] / df['Vol_MA'].replace(0, np.nan)).round(1).fillna(0)
    buy_reason_arr = np.where(
        is_buy,
        "Trend Breakout [Close>HMA20>HMA50] | Vol:" + vol_ratio.astype(str) + "x",
        ""
    )

    # ── Pre-extract arrays (fast loop) ──────────────────────────────
    n            = len(df)
    idx_arr      = df.index
    buy_arr      = is_buy.values
    high_arr     = df['high'].values
    low_arr      = df['low'].values
    close_arr    = df['close'].values
    hma50_arr    = df['HMA50'].values
    atr_arr      = df['ATR'].values
    vol_ma_arr   = df['Vol_MA'].values

    executed_buy_mask    = np.zeros(n, dtype=bool)
    executed_sell_mask   = np.zeros(n, dtype=bool)
    # trailing_stop_arr stores the ACTIVE trailing stop level for each bar
    # (NaN when no position is open — used for chart overlay)
    trailing_stop_arr    = np.full(n, np.nan)

    active_trades = []
    all_log_rows  = []

    for i in range(n):
        hi    = high_arr[i]
        lo    = low_arr[i]
        close = close_arr[i]
        date  = idx_arr[i]
        atr   = atr_arr[i]
        hma50 = hma50_arr[i]

        # ── Update & check existing positions ────────────────────────
        still_open = []
        for pos in active_trades:
            bars_held    = i - pos['entry_idx']
            entry        = pos['entry_price']
            init_sl      = pos['initial_sl']
            trail_sl     = pos['trailing_sl']   # ratchet level
            highest_high = pos['highest_high']

            # 1. Update Highest High
            if hi > highest_high:
                highest_high = hi
                pos['highest_high'] = hi

            # 2. Ratchet the trailing stop — ONLY moves up
            trail_candidate = highest_high - (trail_atr_mult * atr)
            trail_sl        = max(trail_sl, trail_candidate)
            pos['trailing_sl'] = trail_sl

            # Active SL is the higher of initial SL or current trailing SL
            active_sl = max(init_sl, trail_sl)

            # Record trailing stop level on the chart array for this bar
            trailing_stop_arr[i] = max(
                trailing_stop_arr[i] if not np.isnan(trailing_stop_arr[i]) else -np.inf,
                active_sl
            )

            closed_this_bar = False
            exit_reason     = ""
            exit_px         = close  # default: close price

            if bars_held >= T2_MIN_BARS:
                # Layer 1 / Layer 2 — Stop-Loss / Trailing Stop hit (evaluated on Close)
                if close < active_sl:
                    exit_px = close
                    if trail_sl > init_sl:
                        exit_reason = f"Trailing Stop ({trail_sl:.2f})"
                    else:
                        exit_reason = f"Initial SL ({init_sl:.2f})"
                    closed_this_bar = True

                # Layer 3 — Hard trend breakdown: Close < HMA50
                elif close < hma50:
                    exit_px = close
                    exit_reason = "Trend Breakdown (Close < HMA50)"
                    closed_this_bar = True

            if closed_this_bar:
                pnl = (exit_px - entry) / entry
                all_log_rows.append({
                    'Entry Date':   pos['entry_date'],
                    'Exit Date':    date,
                    'Entry Price':  round(entry, 2),
                    'Exit Price':   round(exit_px, 2),
                    'PnL %':        pnl,
                    'Bars Held':    bars_held,
                    'Entry Reason': pos['entry_reason'],
                    'Exit Reason':  exit_reason,
                    'Action':       'FULL_CLOSE',
                    'Status':       'CLOSED',
                })
                executed_sell_mask[i] = True
            else:
                still_open.append(pos)

        active_trades = still_open

        # ── Open new position if Buy signal and slot available ────────
        if buy_arr[i] and len(active_trades) < max_concurrent:
            init_sl_price = close - (init_atr_mult * atr)
            active_trades.append({
                'entry_price':  close,
                'entry_idx':    i,
                'entry_date':   date,
                'entry_reason': buy_reason_arr[i],
                'initial_sl':   init_sl_price,
                'trailing_sl':  init_sl_price,  # starts at initial SL
                'highest_high': hi,
            })
            executed_buy_mask[i] = True

    # ── Mark-to-market: flush remaining open positions ────────────────
    last_close = close_arr[-1]
    last_date  = idx_arr[-1]
    for pos in active_trades:
        entry     = pos['entry_price']
        bars_held = n - 1 - pos['entry_idx']
        pnl_mtm   = (last_close - entry) / entry
        all_log_rows.append({
            'Entry Date':   pos['entry_date'],
            'Exit Date':    pd.NaT,
            'Entry Price':  round(entry, 2),
            'Exit Price':   round(last_close, 2),
            'PnL %':        pnl_mtm,
            'Bars Held':    bars_held,
            'Entry Reason': pos['entry_reason'],
            'Exit Reason':  f"Open (MTM {pnl_mtm:+.1%})",
            'Action':       'OPEN',
            'Status':       'OPEN',
        })

    df['Buy_Signal']      = is_buy
    df['Executed_Buy']    = executed_buy_mask
    df['Executed_Sell']   = executed_sell_mask
    df['Trailing_Stop']   = trailing_stop_arr  # chart overlay series
    df['Buy_Reason']      = buy_reason_arr

    return df, pd.DataFrame(all_log_rows)

# ==========================================
