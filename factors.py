"""
V-ALPHA Quantitative System — Vectorized 3-Tier Factor & Cross-Sectional Engine.

Pure functional module:
- Zero network calls, zero disk I/O, zero UI dependencies
- Zero look-ahead bias (strictly trailing windows; zero negative shifts or center=True)
- Pure vectorized 2D NumPy / Pandas wide-matrix operations (zero iterrows/itertuples/apply)
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from config import VN30_INDEX_SYMBOL, VN30_TICKERS, VAlphaConfig
from data_manager import validate_panel_df


@dataclass(frozen=True)
class FactorPanel:
    """Aligned wide-matrix container holding OHLCV and all vectorized V-ALPHA factors."""

    dates: np.ndarray            # shape (T,), datetime64[ns]
    tickers: tuple[str, ...]     # length N (sorted VN30 constituents present)
    vn30_close: np.ndarray       # shape (T,), float64
    vn30_ret_20d: np.ndarray     # shape (T,), float64
    arrays: dict[str, np.ndarray]  # each shape (T, N)


def _compute_kama_2d(
    close: np.ndarray,
    er: np.ndarray,
    fast: int,
    slow: int,
) -> np.ndarray:
    """Vectorized across tickers (axis=1) Kaufman Adaptive Moving Average recurrence."""
    fast_sc = 2.0 / (fast + 1.0)
    slow_sc = 2.0 / (slow + 1.0)
    sc = (er * (fast_sc - slow_sc) + slow_sc) ** 2

    n_dates, n_tickers = close.shape
    kama = np.full((n_dates, n_tickers), np.nan, dtype=np.float64)

    for t in range(n_dates):
        c_t = close[t]
        sc_t = sc[t]
        if t == 0:
            continue
        prev = kama[t - 1]
        has_prev = np.isfinite(prev)
        valid_now = np.isfinite(c_t) & np.isfinite(sc_t)

        # Seed KAMA on the first bar where ER/SC becomes finite for each ticker
        seed_mask = (~has_prev) & valid_now
        if np.any(seed_mask):
            prev_c = close[t - 1]
            seed = np.where(np.isfinite(prev_c), prev_c, c_t)
            kama[t, seed_mask] = seed[seed_mask] + sc_t[seed_mask] * (c_t[seed_mask] - seed[seed_mask])

        # Standard update where KAMA already initialized
        upd_mask = has_prev & valid_now
        if np.any(upd_mask):
            kama[t, upd_mask] = prev[upd_mask] + sc_t[upd_mask] * (c_t[upd_mask] - prev[upd_mask])

        # Carry forward across isolated missing bars so KAMA never resets to NaN
        carry_mask = has_prev & (~valid_now)
        if np.any(carry_mask):
            kama[t, carry_mask] = prev[carry_mask]

    return kama


def _compute_bearish_rsi_divergence_2d(
    close: np.ndarray,
    rsi: np.ndarray,
    lookback: int,
    min_rsi_drop: float,
) -> np.ndarray:
    """Strictly causal vectorized Bearish RSI Divergence across `(T, N)` matrices.

    True at bar `t` iff:
      1. `Close[t] > max(Close[t-lookback .. t-1])` (new causal lookback closing high)
      2. `RSI[t] <= RSI[t*] - min_rsi_drop`, where `t*` is the bar of the prior
         highest close within `[t-lookback .. t-1]`.
    """
    n_dates, n_tickers = close.shape
    div = np.zeros((n_dates, n_tickers), dtype=bool)
    if n_dates <= lookback:
        return div

    # sliding_window_view shape: (n_dates - lookback + 1, n_tickers, lookback)
    # Index `t - lookback` corresponds to prior window `[t - lookback .. t - 1]`
    close_win = sliding_window_view(close, window_shape=lookback, axis=0)[:-1]
    rsi_win = sliding_window_view(rsi, window_shape=lookback, axis=0)[:-1]

    all_nan = np.all(np.isnan(close_win), axis=2)
    safe_close = np.where(np.isnan(close_win), -np.inf, close_win)

    prior_max_close = np.max(safe_close, axis=2)
    prior_argmax = np.argmax(safe_close, axis=2)
    rsi_at_prior_peak = np.take_along_axis(rsi_win, prior_argmax[..., None], axis=2)[..., 0]

    c_curr = close[lookback:]
    r_curr = rsi[lookback:]
    valid = (~all_nan) & np.isfinite(c_curr) & np.isfinite(r_curr) & np.isfinite(rsi_at_prior_peak)

    div[lookback:] = (
        valid
        & (c_curr > prior_max_close)
        & (r_curr <= (rsi_at_prior_peak - min_rsi_drop))
    )
    return div


def _wilder_ema_df(df: pd.DataFrame, period: int) -> pd.DataFrame:
    """Wilder's smoothed moving average (alpha = 1/period, strictly causal)."""
    return df.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()


def compute_factors(panel_df: pd.DataFrame, cfg: VAlphaConfig) -> FactorPanel:
    """Computes all Tier 1, Tier 2, Tier 3, and Phase 4 factors across the VN30 panel."""
    clean = validate_panel_df(panel_df)

    idx_mask = clean["Ticker"] == VN30_INDEX_SYMBOL
    vn30_df = clean.loc[idx_mask, ["Date", "Close"]].set_index("Date").sort_index()
    eq_df = clean.loc[~idx_mask]

    if eq_df.empty:
        raise ValueError("Market panel contains no equity rows.")

    # Preserve canonical VN30 ticker ordering (plus any extra tickers present in custom fixtures)
    present_set = set(eq_df["Ticker"].unique().tolist())
    ordered_tickers = [t for t in VN30_TICKERS if t in present_set]
    extra_tickers = sorted(present_set - set(ordered_tickers))
    tickers = tuple(ordered_tickers + extra_tickers)

    # Wide 2D matrices (Date x Ticker) — keeps full history even for recent IPOs (TCX, VPL)
    open_df = eq_df.pivot(index="Date", columns="Ticker", values="Open").reindex(columns=tickers).sort_index()
    high_df = eq_df.pivot(index="Date", columns="Ticker", values="High").reindex(columns=tickers).sort_index()
    low_df = eq_df.pivot(index="Date", columns="Ticker", values="Low").reindex(columns=tickers).sort_index()
    close_df = eq_df.pivot(index="Date", columns="Ticker", values="Close").reindex(columns=tickers).sort_index()
    vol_df = eq_df.pivot(index="Date", columns="Ticker", values="Volume").reindex(columns=tickers).sort_index()

    dates_index = close_df.index
    assert dates_index.is_monotonic_increasing and not dates_index.has_duplicates

    # Align VN30 benchmark strictly causally (forward-fill only across prior known index values)
    if not vn30_df.empty:
        vn30_close_s = vn30_df["Close"].reindex(dates_index).ffill()
    else:
        # Synthetic/unit-test fallback if VN30 benchmark omitted: equal-weight cross-sectional close mean
        vn30_close_s = close_df.mean(axis=1)
    vn30_ret_20d_s = vn30_close_s.pct_change(cfg.rs_short_window, fill_method=None)

    prev_close_df = close_df.shift(1)

    # =========================================================================
    # SHARED CORE INDICATORS: TR, ATR_14, SMA50(ATR_14), ADX_14, RSI_14, VOL_MA
    # =========================================================================
    hl = high_df - low_df
    hc = (high_df - prev_close_df).abs()
    lc = (low_df - prev_close_df).abs()
    tr_arr = np.fmax(hl.to_numpy(dtype=np.float64), np.fmax(hc.to_numpy(dtype=np.float64), lc.to_numpy(dtype=np.float64)))
    tr_df = pd.DataFrame(tr_arr, index=dates_index, columns=tickers)

    atr_14 = _wilder_ema_df(tr_df, cfg.atr_period)
    sma50_atr14 = atr_14.rolling(cfg.atr_sma_period, min_periods=cfg.atr_sma_period).mean()
    sma20_vol = vol_df.rolling(cfg.liq_window, min_periods=cfg.liq_window).mean()
    sma20_vol_prev = sma20_vol.shift(1)

    # Wilder ADX(14)
    up_move = high_df.diff()
    down_move = -low_df.diff()
    plus_dm = up_move.where((up_move > down_move) & (up_move > 0.0), 0.0).where(high_df.notna())
    minus_dm = down_move.where((down_move > up_move) & (down_move > 0.0), 0.0).where(low_df.notna())

    tr_smooth = _wilder_ema_df(tr_df, cfg.adx_period)
    plus_smooth = _wilder_ema_df(plus_dm, cfg.adx_period)
    minus_smooth = _wilder_ema_df(minus_dm, cfg.adx_period)

    plus_di = 100.0 * plus_smooth / tr_smooth.replace(0.0, np.nan)
    minus_di = 100.0 * minus_smooth / tr_smooth.replace(0.0, np.nan)
    di_sum = plus_di + minus_di
    dx = (100.0 * (plus_di - minus_di).abs() / di_sum.replace(0.0, np.nan)).fillna(0.0).where(di_sum.notna())
    adx_14 = _wilder_ema_df(dx, cfg.adx_period)

    # Wilder RSI(14)
    delta = close_df.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = _wilder_ema_df(gain, cfg.rsi_period)
    avg_loss = _wilder_ema_df(loss, cfg.rsi_period)
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi_14 = 100.0 - (100.0 / (1.0 + rs))
    # Handle zero-loss (RSI=100) and flat (RSI=50) cleanly
    both_zero = (avg_gain == 0.0) & (avg_loss == 0.0)
    only_loss_zero = (avg_loss == 0.0) & (avg_gain > 0.0)
    rsi_14 = rsi_14.where(~only_loss_zero, 100.0).where(~both_zero, 50.0)

    # =========================================================================
    # TIER 1: MARKET REGIME & ADAPTIVE MOVING AVERAGE (PER-TICKER)
    # =========================================================================
    price_change_n = (close_df - close_df.shift(cfg.er_period)).abs()
    volatility_sum_n = close_df.diff().abs().rolling(cfg.er_period, min_periods=cfg.er_period).sum()
    er_10 = (price_change_n / volatility_sum_n.replace(0.0, np.nan)).where(volatility_sum_n.notna())
    er_10 = er_10.where(volatility_sum_n != 0.0, 0.0)

    kama_arr = _compute_kama_2d(
        close_df.to_numpy(dtype=np.float64),
        er_10.to_numpy(dtype=np.float64),
        cfg.kama_fast,
        cfg.kama_slow,
    )
    kama_df = pd.DataFrame(kama_arr, index=dates_index, columns=tickers)

    tr_sum_chop = tr_df.rolling(cfg.chop_period, min_periods=cfg.chop_period).sum()
    hh_chop = high_df.rolling(cfg.chop_period, min_periods=cfg.chop_period).max()
    ll_chop = low_df.rolling(cfg.chop_period, min_periods=cfg.chop_period).min()
    hl_range_chop = hh_chop - ll_chop
    chop_ratio = tr_sum_chop / hl_range_chop.replace(0.0, np.nan)
    chop_14 = 100.0 * np.log10(chop_ratio.where(chop_ratio > 0.0)) / np.log10(float(cfg.chop_period))

    tier1_pass = (
        (close_df > kama_df)
        & (kama_df > kama_df.shift(1))
        & (er_10 >= cfg.er_min)
        & (chop_14 < cfg.chop_max)
        & (adx_14 > cfg.adx_min)
    ).fillna(False)

    # =========================================================================
    # TIER 2: LIQUIDITY GATE & ATR-NORMALIZED CROSS-SECTIONAL RS RANKING
    # =========================================================================
    # Prices are already normalized to full VND in market_panel.parquet
    liq_20d_vnd = (close_df * vol_df).rolling(cfg.liq_window, min_periods=cfg.liq_window).mean()
    liquid_ok = (liq_20d_vnd >= cfg.min_liquidity_vnd).fillna(False)

    atr_safe = atr_14.where(atr_14 > 0.0)
    rs_short = (close_df - close_df.shift(cfg.rs_short_window)) / atr_safe
    rs_long = (close_df - close_df.shift(cfg.rs_long_window)) / atr_safe
    rs_score_raw = 0.5 * rs_short + 0.5 * rs_long
    rs_score_liquid = rs_score_raw.where(liquid_ok)

    # Cross-sectional rank across all liquid VN30 tickers on each date t
    vn30_rank = rs_score_liquid.rank(axis=1, ascending=False, method="min")
    ret_20d = close_df.pct_change(cfg.rs_short_window, fill_method=None)
    outperforms_vn30 = ret_20d.gt(vn30_ret_20d_s, axis=0)

    tier2_pass = (
        liquid_ok
        & (vn30_rank <= cfg.rs_top_n)
        & outperforms_vn30
    ).fillna(False)

    # =========================================================================
    # TIER 3: SQUEEZE / CAUSAL VCP & RELEASE BAR BREAKOUT
    # =========================================================================
    bb_mid = close_df.rolling(cfg.bb_period, min_periods=cfg.bb_period).mean()
    bb_std = close_df.rolling(cfg.bb_period, min_periods=cfg.bb_period).std(ddof=0)
    bb_upper = bb_mid + cfg.bb_std * bb_std
    bb_lower = bb_mid - cfg.bb_std * bb_std

    kc_mid = close_df.ewm(span=cfg.kc_period, min_periods=cfg.kc_period, adjust=False).mean()
    kc_upper = kc_mid + cfg.kc_atr_mult * atr_14
    kc_lower = kc_mid - cfg.kc_atr_mult * atr_14

    squeeze_bar = ((bb_upper < kc_upper) & (bb_lower > kc_lower)).astype(np.float64)
    squeeze_on = (
        squeeze_bar.rolling(cfg.squeeze_window, min_periods=cfg.squeeze_window).sum()
        >= cfg.squeeze_min_bars
    ).fillna(False)

    # Causal VCP Contraction: [t-20..t-11] vs [t-10..t-1]
    w_vcp = cfg.vcp_window
    delta_p_prev = (
        high_df.shift(w_vcp + 1).rolling(w_vcp, min_periods=w_vcp).max()
        - low_df.shift(w_vcp + 1).rolling(w_vcp, min_periods=w_vcp).min()
    )
    delta_p_curr = (
        high_df.shift(1).rolling(w_vcp, min_periods=w_vcp).max()
        - low_df.shift(1).rolling(w_vcp, min_periods=w_vcp).min()
    )
    min_vol_recent = vol_df.shift(1).rolling(w_vcp, min_periods=w_vcp).min()

    vcp_on = (
        (delta_p_prev > 0.0)
        & (delta_p_curr < cfg.vcp_range_ratio * delta_p_prev)
        & (min_vol_recent < cfg.vcp_vol_ratio * sma20_vol_prev)
    ).fillna(False)

    # Release Bar Momentum Rules (Stage 1/2 Base Breakout)
    prior_high_20 = high_df.shift(1).rolling(cfg.breakout_window, min_periods=cfg.breakout_window).max()
    breakout_20d = close_df > prior_high_20

    candle_range = high_df - low_df
    candle_conviction = pd.DataFrame(
        np.where(
            candle_range.to_numpy(dtype=np.float64) > 0.0,
            (close_df.to_numpy(dtype=np.float64) - open_df.to_numpy(dtype=np.float64))
            / np.where(candle_range.to_numpy(dtype=np.float64) > 0.0, candle_range.to_numpy(dtype=np.float64), 1.0),
            0.0,
        ),
        index=dates_index,
        columns=tickers,
    )
    conviction_ok = candle_conviction >= cfg.conviction_min
    vol_surge = vol_df >= (cfg.vol_surge_mult * sma20_vol_prev)
    atr_surge = atr_14 > (cfg.atr_surge_mult * sma50_atr14)

    base_breakout = (breakout_20d & conviction_ok & vol_surge & atr_surge).fillna(False)
    tier3_trigger = ((squeeze_on | vcp_on) & (bb_upper > kc_upper) & base_breakout).fillna(False)

    # =========================================================================
    # PHASE 4 AUXILIARY SIGNALS: 20-BAR Z-SCORE & CAUSAL BEARISH RSI DIVERGENCE
    # =========================================================================
    z_mean = close_df.rolling(cfg.zscore_window, min_periods=cfg.zscore_window).mean()
    z_std = close_df.rolling(cfg.zscore_window, min_periods=cfg.zscore_window).std(ddof=0)
    z_score_20 = ((close_df - z_mean) / z_std.replace(0.0, np.nan)).fillna(0.0).where(z_mean.notna())

    bearish_rsi_div = _compute_bearish_rsi_divergence_2d(
        close_df.to_numpy(dtype=np.float64),
        rsi_14.to_numpy(dtype=np.float64),
        cfg.rsi_div_lookback,
        cfg.rsi_div_drop_min,
    )

    arrays: dict[str, np.ndarray] = {
        "open": open_df.to_numpy(dtype=np.float64),
        "high": high_df.to_numpy(dtype=np.float64),
        "low": low_df.to_numpy(dtype=np.float64),
        "close": close_df.to_numpy(dtype=np.float64),
        "prev_close": prev_close_df.to_numpy(dtype=np.float64),
        "volume": vol_df.to_numpy(dtype=np.float64),
        "atr_14": atr_14.to_numpy(dtype=np.float64),
        "sma50_atr14": sma50_atr14.to_numpy(dtype=np.float64),
        "sma20_vol": sma20_vol.to_numpy(dtype=np.float64),
        "sma20_vol_prev": sma20_vol_prev.to_numpy(dtype=np.float64),
        "liq_20d_vnd": liq_20d_vnd.to_numpy(dtype=np.float64),
        "er_10": er_10.to_numpy(dtype=np.float64),
        "kama": kama_arr,
        "chop_14": chop_14.to_numpy(dtype=np.float64),
        "adx_14": adx_14.to_numpy(dtype=np.float64),
        "rsi_14": rsi_14.to_numpy(dtype=np.float64),
        "rs_score": rs_score_raw.to_numpy(dtype=np.float64),
        "rs_score_liquid": rs_score_liquid.to_numpy(dtype=np.float64),
        "vn30_rank": vn30_rank.to_numpy(dtype=np.float64),
        "ret_20d": ret_20d.to_numpy(dtype=np.float64),
        "bb_upper": bb_upper.to_numpy(dtype=np.float64),
        "bb_lower": bb_lower.to_numpy(dtype=np.float64),
        "kc_upper": kc_upper.to_numpy(dtype=np.float64),
        "kc_lower": kc_lower.to_numpy(dtype=np.float64),
        "z_score_20": z_score_20.to_numpy(dtype=np.float64),
        "liquid_ok": liquid_ok.to_numpy(dtype=bool),
        "tier1_pass": tier1_pass.to_numpy(dtype=bool),
        "tier2_pass": tier2_pass.to_numpy(dtype=bool),
        "squeeze_on": squeeze_on.to_numpy(dtype=bool),
        "vcp_on": vcp_on.to_numpy(dtype=bool),
        "base_breakout": base_breakout.to_numpy(dtype=bool),
        "tier3_trigger": tier3_trigger.to_numpy(dtype=bool),
        "bearish_rsi_div": bearish_rsi_div,
    }

    return FactorPanel(
        dates=dates_index.to_numpy(dtype="datetime64[ns]"),
        tickers=tickers,
        vn30_close=vn30_close_s.to_numpy(dtype=np.float64),
        vn30_ret_20d=vn30_ret_20d_s.to_numpy(dtype=np.float64),
        arrays=arrays,
    )


def compose_entry_mask(factors: FactorPanel, cfg: VAlphaConfig) -> np.ndarray:
    """Combines mandatory 30B VND liquidity floor with active strategy module masks."""
    mask = (
        factors.arrays["tier3_trigger"].copy()
        if cfg.use_tier3_squeeze
        else factors.arrays["base_breakout"].copy()
    )
    # Mandatory 20D liquidity floor (30B VND) runs independently of Tier 2 Top-5 RS gate
    mask &= factors.arrays["liquid_ok"]
    if cfg.use_tier1_regime:
        mask &= factors.arrays["tier1_pass"]
    if cfg.use_tier2_rs_rank:
        mask &= factors.arrays["tier2_pass"]
    return mask
