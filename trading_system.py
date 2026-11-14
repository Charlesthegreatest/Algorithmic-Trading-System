# =============================================================================
# QUANTITATIVE TRADING DASHBOARD v2.0
# =============================================================================
import sys
sys.stdout.reconfigure(encoding="utf-8")

import warnings
import zlib
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots
from scipy.signal import argrelextrema
warnings.filterwarnings("ignore")

try:
    from vnstock.api.quote import Quote as VnQuote  # type: ignore[import]
    VNSTOCK_AVAILABLE = True
except Exception:
    VNSTOCK_AVAILABLE = False

# ==========================================
# CONFIGURATION & PAGE SETUP
# ==========================================
st.set_page_config(layout="wide", page_title="Quant Dashboard v2.0", page_icon="📈")

st.markdown("""
<style>
    /* Premium dark mode aesthetics with glassmorphism & micro-animations */
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600&family=JetBrains+Mono:wght@400;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
    .stApp { 
        background: linear-gradient(135deg, #090c10 0%, #161b22 100%);
        color: #c9d1d9;
    }
    
    /* Glowing Headers */
    h1, h2, h3 {
        color: #f0f6fc !important;
        text-shadow: 0 0 10px rgba(255,255,255,0.1);
    }
    
    /* Metric Cards Glassmorphism */
    div[data-testid="metric-container"] {
        background: rgba(30, 33, 41, 0.6);
        backdrop-filter: blur(10px);
        -webkit-backdrop-filter: blur(10px);
        border: 1px solid rgba(255, 255, 255, 0.08);
        padding: 15px 20px;
        border-radius: 12px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
        transition: transform 0.2s cubic-bezier(0.4, 0, 0.2, 1), box-shadow 0.2s ease-in-out;
    }
    div[data-testid="metric-container"]:hover {
        transform: translateY(-3px);
        box-shadow: 0 12px 40px 0 rgba(0, 0, 0, 0.4);
        border: 1px solid rgba(255, 255, 255, 0.15);
    }
    
    /* Sleek Expanders */
    .streamlit-expanderHeader {
        font-weight: 600 !important;
        background-color: rgba(255, 255, 255, 0.02) !important;
        border-radius: 8px !important;
        transition: all 0.2s ease;
    }
    .streamlit-expanderHeader:hover {
        background-color: rgba(255, 255, 255, 0.05) !important;
    }
    
    /* Sidebar Styling */
    [data-testid="stSidebar"] {
        background-color: #0d1117 !important;
        border-right: 1px solid rgba(255, 255, 255, 0.05);
    }
    
    /* DataFrames with Monospace Numbers */
    .dataframe {
        font-family: 'JetBrains Mono', monospace;
    }
    
    /* Primary Buttons */
    div.stButton > button:first-child {
        background: linear-gradient(90deg, #238636 0%, #2ea043 100%);
        color: white;
        border: none;
        border-radius: 6px;
        padding: 0.5rem 1rem;
        font-weight: 600;
        transition: all 0.2s ease;
    }
    div.stButton > button:first-child:hover {
        transform: scale(1.02);
        box-shadow: 0 0 15px rgba(46, 160, 67, 0.4);
    }
</style>
""", unsafe_allow_html=True)

# Initialize session state for raw data
if "raw_data" not in st.session_state:
    st.session_state.raw_data = pd.DataFrame()
if "current_symbol" not in st.session_state:
    st.session_state.current_symbol = "FPT"
if "is_real_data" not in st.session_state:
    st.session_state.is_real_data = False
if "data_err_msg" not in st.session_state:
    st.session_state.data_err_msg = ""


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

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_historical_data(symbol: str, start_date: str, end_date: str):
    """Fetches historical OHLCV data from vnstock (with synthetic fallback) and caches it."""
    if VNSTOCK_AVAILABLE:
        try:
            q = VnQuote(symbol=symbol, source='VCI')
            raw = q.history(start=start_date, end=end_date, interval='1D')
            if raw is not None and len(raw) > 0:
                df = raw.copy()
                df["time"] = pd.to_datetime(df["time"])
                df = df.set_index("time").sort_index()
                df = df[~df.index.duplicated(keep="last")]
                df = df[["open", "high", "low", "close", "volume"]].astype(float)
                return df, True, None
            return _generate_sample_data(symbol, start_date, end_date), False, "vnstock returned no rows."
        except Exception as exc:
            return _generate_sample_data(symbol, start_date, end_date), False, f"Fetch failed: {exc}"
    return _generate_sample_data(symbol, start_date, end_date), False, "vnstock not installed."


# ==========================================
# MODULE 2: INDICATOR & LOGIC ENGINE
# ==========================================
def calc_divergence(df, ind_col, order=5, min_lookback=5, max_lookback=30):
    """Calculates Bullish and Bearish Divergences with look-ahead bias prevention."""
    min_idx = argrelextrema(df['low'].values, np.less, order=order)[0]
    max_idx = argrelextrema(df['high'].values, np.greater, order=order)[0]
    
    ind_min_idx = argrelextrema(df[ind_col].values, np.less, order=order)[0]
    ind_max_idx = argrelextrema(df[ind_col].values, np.greater, order=order)[0]
    
    bullish_div = pd.Series(False, index=df.index)
    bearish_div = pd.Series(False, index=df.index)
    
    valid_min_idx = np.intersect1d(min_idx, ind_min_idx)
    valid_max_idx = np.intersect1d(max_idx, ind_max_idx)
    
    lows = df['low'].values
    highs = df['high'].values
    inds = df[ind_col].values
    
    for i in range(len(valid_min_idx)):
        idx2 = valid_min_idx[i]
        for j in range(i-1, -1, -1):
            idx1 = valid_min_idx[j]
            dist = idx2 - idx1
            if dist < min_lookback:
                continue
            if dist > max_lookback:
                break
            if lows[idx2] < lows[idx1] and inds[idx2] > inds[idx1]:
                signal_idx = idx2 + order
                if signal_idx < len(df):
                    bullish_div.iloc[signal_idx] = True
                break
                
    for i in range(len(valid_max_idx)):
        idx2 = valid_max_idx[i]
        for j in range(i-1, -1, -1):
            idx1 = valid_max_idx[j]
            dist = idx2 - idx1
            if dist < min_lookback:
                continue
            if dist > max_lookback:
                break
            if highs[idx2] > highs[idx1] and inds[idx2] < inds[idx1]:
                signal_idx = idx2 + order
                if signal_idx < len(df):
                    bearish_div.iloc[signal_idx] = True
                break
                
    return bullish_div, bearish_div

def calculate_indicators(df: pd.DataFrame, params: dict) -> pd.DataFrame:
    """Calculates all required technical indicators."""
    df = df.copy()
    
    # 1. Bollinger Bands (Market Regime)
    df['SMA'] = df['close'].rolling(window=params['bb_win']).mean()
    df['STD'] = df['close'].rolling(window=params['bb_win']).std()
    df['BB_Up'] = df['SMA'] + (df['STD'] * params['bb_std'])
    df['BB_Low'] = df['SMA'] - (df['STD'] * params['bb_std'])
    df['BB_Width'] = (df['BB_Up'] - df['BB_Low']) / df['SMA']
    df['BB_Width_Min_20'] = df['BB_Width'].rolling(window=20).min()
    df['Macro_Trend'] = df['close'].rolling(window=50).mean()
    
    # 2. RSI (Signal Trigger)
    delta = df['close'].diff()
    gain = delta.where(delta > 0, 0.0)
    loss = -delta.where(delta < 0, 0.0)
    avg_gain = gain.ewm(alpha=1 / params['rsi_win'], min_periods=params['rsi_win'], adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / params['rsi_win'], min_periods=params['rsi_win'], adjust=False).mean()
    rs = avg_gain / avg_loss
    df['RSI'] = 100 - (100 / (1 + rs))
    
    # 3. MACD (Signal Trigger)
    df['EMA_Fast'] = df['close'].ewm(span=params['macd_fast'], adjust=False).mean()
    df['EMA_Slow'] = df['close'].ewm(span=params['macd_slow'], adjust=False).mean()
    df['MACD'] = df['EMA_Fast'] - df['EMA_Slow']
    df['MACD_Signal'] = df['MACD'].ewm(span=params['macd_sig'], adjust=False).mean()
    df['MACD_Hist'] = df['MACD'] - df['MACD_Signal']
    
    # 4. Volume (Confirmation)
    df['Vol_MA'] = df['volume'].rolling(window=params['vol_win']).mean()

    # 4b. Volume Color Classification (Patch 2.02)
    # Green volume = bullish candle (close > open) — buying pressure
    # Red volume   = bearish candle (close < open) — selling pressure
    df['Vol_Green'] = df['volume'].where(df['close'] > df['open'], 0.0)
    df['Vol_Red']   = df['volume'].where(df['close'] < df['open'], 0.0)

    # 5. Market Regime (Patch 1 & 2.05 — Traffic Light System)
    # Price_EMA20 and Price_MA50 define the trending environment.
    # These are always computed independently of the Bollinger SMA
    # to give a clean trend-following reference.
    df['Price_EMA20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['Price_MA50'] = df['close'].rolling(window=50).mean()

    # 6. Divergences
    div_order = params.get('div_order', 4)
    div_lookback = params.get('div_lookback', 30)
    df['Bull_Div_RSI'], df['Bear_Div_RSI'] = calc_divergence(df, 'RSI', order=div_order, max_lookback=div_lookback)
    df['Bull_Div_MACD'], df['Bear_Div_MACD'] = calc_divergence(df, 'MACD_Hist', order=div_order, max_lookback=div_lookback)

    # Drop rows with NaN resulting from rolling windows so signals calculate correctly
    return df.dropna()

def generate_signals_and_backtest(df: pd.DataFrame, params: dict):
    """Applies Dual-Mode logic and simulates trades."""
    # -----------------------------------------------------------------
    # PRICE LIMIT EXCEPTIONS (VN STOCK)
    # Ceiling = close ≥ prev_close * 1.068 (upper circuit)
    # Floor   = close ≤ prev_close * 0.932 (lower circuit)
    # NOTE: Ceiling bypass applies ONLY to Breakout mode (a ceiling lock
    #       is a strong momentum event, NOT a mean-reversion signal).
    #       Floor bypass applies to SELL confirmation.
    # -----------------------------------------------------------------
    prev_close = df['close'].shift(1)
    is_ceiling = df['close'] >= (prev_close * 1.068)
    is_floor   = df['close'] <= (prev_close * 0.932)

    # =================================================================
    # MARKET REGIME FILTER — Traffic Light System (Patch 2.05)
    # Regime_Up   = EMA20 > SMA50  (uptrend:  allow MR pullbacks + BO)
    # Regime_Down = EMA20 <= SMA50 (downtrend: block BO, allow MR only with Div)
    # =================================================================
    regime_up   = df['Price_EMA20'] > df['Price_MA50']
    regime_down = ~regime_up

    # =================================================================
    # MODE 1: MEAN REVERSION — Independent Boolean Mask
    # Uses its OWN isolated parameters: mr_vol_mult, mr_rsi_os
    # Gate: GREEN volume spike only (bullish candles confirm entry)
    # Valid in BOTH regimes (uptrend pullback + downtrend bounce)
    # =================================================================
    mr_vol_mult = params.get('mr_vol_mult', 1.5)
    mr_rsi_os   = params.get('mr_rsi_os',  30)

    vol_gate_m1 = df['Vol_Green'] > (mr_vol_mult * df['Vol_MA'])

    m1_c1 = df['low'] <= df['BB_Low']                            # Price touches/breaks lower band
    m1_c2 = df['RSI'] < mr_rsi_os                                # RSI oversold (MR threshold)
    m1_c3 = (df['MACD_Hist'] > df['MACD_Hist'].shift(1)) & \
            (df['MACD_Hist'].shift(1) > df['MACD_Hist'].shift(2)) & \
            (df['MACD_Hist'] < 0)                                # MACD turning up for 2 bars in negative territory
    m1_c4 = df['Bull_Div_RSI']                                    # +1 RSI bullish divergence
    m1_c5 = df['Bull_Div_MACD']                                   # +1 MACD bullish divergence
    m1_c6 = regime_up                                             # +1 EMA Alignment

    m1_score = (m1_c1.astype(int) + m1_c2.astype(int) +
                m1_c3.astype(int) + m1_c4.astype(int) +
                m1_c5.astype(int) + m1_c6.astype(int))

    is_mr_buy_raw = vol_gate_m1 & (m1_score >= params.get('buy_threshold', 3))

    # =================================================================
    # MODE 2: MOMENTUM BREAKOUT — Independent Boolean Mask
    # Uses its OWN isolated parameters: bo_vol_mult, bo_rsi_thresh
    # Gate: GREEN volume spike > bo_vol_mult × Vol_MA  OR  ceiling lock
    # Only valid in Regime_Up (blocked in downtrends by Traffic Light)
    # =================================================================
    bo_vol_mult    = params.get('bo_vol_mult',   2.0)
    bo_rsi_thresh  = params.get('bo_rsi_thresh', 50)

    vol_gate_m2 = (df['Vol_Green'] > (bo_vol_mult * df['Vol_MA'])) | is_ceiling

    m2_c1 = df['BB_Width'] <= (df['BB_Width_Min_20'] * 1.1)      # Squeeze (BB narrowing)
    m2_c2 = df['close'] > df['BB_Up']                             # Price breaks above upper band
    m2_c3 = (df['RSI'] > bo_rsi_thresh) & \
            (df['RSI'] > df['RSI'].shift(1))                       # RSI above BO threshold & rising
    m2_c4 = df['Bull_Div_RSI']                                    # +1 RSI bullish divergence
    m2_c5 = df['Bull_Div_MACD']                                   # +1 MACD bullish divergence
    m2_c6 = (df['MACD_Hist'] > df['MACD_Hist'].shift(1)) & (df['MACD_Hist'].shift(1) > 0) # MACD expansion

    m2_score = (m2_c1.astype(int) + m2_c2.astype(int) +
                m2_c3.astype(int) + m2_c4.astype(int) +
                m2_c5.astype(int) + m2_c6.astype(int))

    if params.get('enable_breakout', False):
        is_bo_buy_raw = vol_gate_m2 & (m2_score >= params.get('breakout_threshold', 3))
    else:
        is_bo_buy_raw = pd.Series(False, index=df.index)

    # =================================================================
    # TRAFFIC LIGHT MERGE — Regime-gated final signal (Patch 2.05)
    # Uptrend   → both MR and BO allowed
    # Downtrend → only MR allowed, ONLY IF a valid Bullish Divergence is present; BO is hard-blocked
    # =================================================================
    mr_div_present  = df['Bull_Div_RSI'] | df['Bull_Div_MACD']
    is_mr_buy       = is_mr_buy_raw & (regime_up | (regime_down & mr_div_present))

    is_mean_reversion_buy = is_mr_buy                           # alias for downstream code
    is_breakout_buy       = regime_up & is_bo_buy_raw           # BO blocked in downtrend

    df['Buy_Signal'] = is_breakout_buy | is_mean_reversion_buy

    # -----------------------------------------------------------------
    # Strategy Mode Tagging — now regime-aware
    # Priority: Dual Confluence > MR > BO (within their allowed regimes)
    # -----------------------------------------------------------------
    df['Strategy_Mode'] = np.select(
        condlist=[
            is_mean_reversion_buy & is_breakout_buy,
            is_breakout_buy,
            regime_up & is_mean_reversion_buy,
            regime_down & is_mean_reversion_buy,
        ],
        choicelist=[
            "Uptrend - Dual Confluence",
            "Uptrend - Breakout",
            "Uptrend - Mean Reversion",
            "Downtrend - Mean Reversion",
        ],
        default=""
    )

    # -----------------------------------------------------------------
    # Signal Strength — raw score of the active mode
    # -----------------------------------------------------------------
    df['Signal_Strength'] = np.select(
        condlist=[
            is_mean_reversion_buy & is_breakout_buy,
            is_mean_reversion_buy,
            is_breakout_buy,
        ],
        choicelist=[
            np.maximum(m1_score, m2_score),
            m1_score,
            m2_score,
        ],
        default=0
    )

    # =================================================================
    # SELL LOGIC — Independent Scoring
    # Gate: RED volume spike (bearish candles signal exit pressure)
    #       OR floor-lock (no bid-side liquidity — forced exit condition)
    # =================================================================
    vol_gate_sell = (df['Vol_Red'] > (1.0 * df['Vol_MA'])) | is_floor

    s_c1 = df['high'] >= df['BB_Up']                                              # Price tags upper band
    s_c2 = df['RSI'] >= params['rsi_ob']                                          # RSI overbought
    s_c3 = (df['MACD_Hist'] < df['MACD_Hist'].shift(1)) | (df['MACD_Hist'] < 0) # MACD turning down
    s_c4 = df['Bear_Div_RSI']                                                     # +1 RSI bearish divergence
    s_c5 = df['Bear_Div_MACD']                                                    # +1 MACD bearish divergence

    sell_score = (s_c1.astype(int) + s_c2.astype(int) + s_c3.astype(int) +
                  s_c4.astype(int) + s_c5.astype(int))

    df['Sell_Signal'] = vol_gate_sell & (sell_score >= params.get('sell_threshold', 2))

    # =================================================================
    # PRE-COMPUTE BUY/SELL REASON STRINGS
    # =================================================================
    vol_ratio_arr  = (df['volume'] / df['Vol_MA'].replace(0, np.nan)).round(1).fillna(0)
    rsi_arr        = df['RSI'].round(1)
    is_ceiling_arr = is_ceiling
    is_floor_arr   = is_floor

    def _build_buy_reason_series(strategy_mode_col):
        """Builds a human-readable trigger string for every BUY bar."""
        reasons = []
        for i in range(len(df)):
            mode = strategy_mode_col.iloc[i]
            if not mode:
                reasons.append("")
                continue
            parts = []
            # Regime prefix
            regime_tag = "Uptrend" if regime_up.iloc[i] else "Downtrend"
            if "Mean Reversion" in mode:
                tags = []
                if m1_c1.iloc[i]:  tags.append("BB Lower")
                if m1_c2.iloc[i]:  tags.append(f"RSI:{rsi_arr.iloc[i]:.0f}")
                if m1_c3.iloc[i]:  tags.append("MACD\u2191(2b)")
                if m1_c4.iloc[i]:  tags.append("RSI Div")
                if m1_c5.iloc[i]:  tags.append("MACD Div")
                if m1_c6.iloc[i]:  tags.append("EMA Align")
                tags.append(f"Vol:{vol_ratio_arr.iloc[i]}x")
                parts.append(f"{regime_tag}/MeanRev [{' | '.join(tags)}]")
            if "Breakout" in mode:
                tags = []
                if m2_c1.iloc[i]:             tags.append("BB Squeeze")
                if m2_c2.iloc[i]:             tags.append("BB Breakout")
                if m2_c3.iloc[i]:             tags.append(f"RSI:{rsi_arr.iloc[i]:.0f}")
                if m2_c4.iloc[i]:             tags.append("RSI Div")
                if m2_c5.iloc[i]:             tags.append("MACD Div")
                if m2_c6.iloc[i]:             tags.append("MACD Exp")
                if is_ceiling_arr.iloc[i]:    tags.append("Ceiling Lock")
                tags.append(f"Vol:{vol_ratio_arr.iloc[i]}x")
                parts.append(f"{regime_tag}/Breakout [{' | '.join(tags)}]")
            reasons.append(" + ".join(parts))
        return reasons

    def _build_sell_reason_series():
        """Builds a human-readable exit string for every SELL bar."""
        reasons = []
        for i in range(len(df)):
            if not df['Sell_Signal'].iloc[i]:
                reasons.append("")
                continue
            tags = []
            if s_c1.iloc[i]:             tags.append("BB Upper")
            if s_c2.iloc[i]:             tags.append(f"RSI OB:{rsi_arr.iloc[i]:.0f}")
            if s_c3.iloc[i]:             tags.append("MACD\u2193")
            if s_c4.iloc[i]:             tags.append("RSI Bear Div")
            if s_c5.iloc[i]:             tags.append("MACD Bear Div")
            if is_floor_arr.iloc[i]:     tags.append("Floor Lock")
            tags.append(f"Vol:{vol_ratio_arr.iloc[i]}x")
            reasons.append(f"Exit [{' | '.join(tags)}]")
        return reasons

    df['Buy_Reason']  = _build_buy_reason_series(df['Strategy_Mode'])
    df['Sell_Reason'] = _build_sell_reason_series()

    # =================================================================
    # BACKTEST EXECUTION — Multi-Position Pyramiding Engine (v2.03)
    #
    # Architecture:
    #   active_trades : list of open position dicts
    #   Each position tracks:
    #     entry_price, entry_idx, entry_date, entry_reason, strength
    #     remaining_size  (1.0 = 100% of position)
    #     tp1_triggered   (bool)
    #     sl_price        (dynamic — moves to break-even after TP1)
    # =================================================================
    T2_MIN_BARS = 2  # Vietnam T+2 settlement rule

    max_concurrent = params.get('max_concurrent', 3)
    sl_pct         = params.get('sl_pct', 5.0)   / 100.0
    tp1_pct        = params.get('tp1_pct', 8.0)  / 100.0
    tp1_ratio      = params.get('tp1_ratio', 50.0) / 100.0

    active_trades  = []  # list of open position dicts
    all_log_rows   = []  # final flat trade log

    # Pre-extract numpy arrays
    idx_arr         = df.index
    buy_arr         = df['Buy_Signal'].values
    sell_arr        = df['Sell_Signal'].values
    open_arr        = df['open'].values
    high_arr        = df['high'].values
    low_arr         = df['low'].values
    close_arr       = df['close'].values
    mode_arr        = df['Strategy_Mode'].values
    strength_arr    = df['Signal_Strength'].values
    buy_reason_arr  = df['Buy_Reason'].values
    sell_reason_arr = df['Sell_Reason'].values

    executed_buy_mask  = np.zeros(len(df), dtype=bool)
    executed_sell_mask = np.zeros(len(df), dtype=bool)

    for i in range(len(df)):
        hi    = high_arr[i]
        lo    = low_arr[i]
        close = close_arr[i]
        date  = idx_arr[i]
        sell_reason = sell_reason_arr[i]

        # ── Process existing positions (SL / TP1 / Technical Exit) ────
        still_open = []
        for pos in active_trades:
            bars_held    = i - pos['entry_idx']
            entry        = pos['entry_price']
            remaining    = pos['remaining_size']
            tp1_done     = pos['tp1_triggered']
            sl_price     = pos['sl_price']
            partial_rows = pos['partial_rows']

            closed_this_bar = False

            # --- Hard Stop-Loss check (uses bar low) ---
            if lo <= sl_price and bars_held >= T2_MIN_BARS:
                exit_px  = sl_price  # filled at SL level
                pnl_sl   = (exit_px - entry) / entry
                sl_label = "Break-even SL" if tp1_done else f"Hard SL ({sl_pct*100:.1f}%)"

                # Build full-trade weighted PnL summary
                chunks = partial_rows + [{
                    'pnl': pnl_sl, 'weight': remaining,
                    'label': f"{sl_label} {pnl_sl:+.1%} ({remaining*100:.0f}%)"
                }]
                w_pnl, summary = _calc_weighted_pnl(chunks)
                dur = bars_held

                all_log_rows.append({
                    'Entry Date':        pos['entry_date'],
                    'Exit Date':         date,
                    'Entry Price':       round(entry, 2),
                    'Exit Price':        round(exit_px, 2),
                    'PnL %':             w_pnl,
                    'Reason / Triggers': pos['entry_reason'],
                    'Exit Reason':       f"Full Exit [{summary} → Weighted: {w_pnl:+.1%}] (Bars: {dur})",
                    'Signal Strength':   f"{pos['strength']}/5",
                    'Action':            'FULL_CLOSE',
                    'Status':            'CLOSED',
                })
                executed_sell_mask[i] = True
                closed_this_bar = True

            # --- Partial Take-Profit 1 (uses bar high) ---
            elif not tp1_done and hi >= entry * (1 + tp1_pct):
                sold_size    = tp1_ratio          # e.g. 0.5
                kept_size    = remaining - sold_size
                tp1_exit_px  = entry * (1 + tp1_pct)
                pnl_tp1      = (tp1_exit_px - entry) / entry

                partial_rows.append({
                    'pnl': pnl_tp1, 'weight': sold_size,
                    'label': f"TP1 {pnl_tp1:+.1%} ({sold_size*100:.0f}%)"
                })

                all_log_rows.append({
                    'Entry Date':        pos['entry_date'],
                    'Exit Date':         date,
                    'Entry Price':       round(entry, 2),
                    'Exit Price':        round(tp1_exit_px, 2),
                    'PnL %':             pnl_tp1,
                    'Reason / Triggers': pos['entry_reason'],
                    'Exit Reason':       f"Partial Exit [TP1 Hit: Sold {sold_size*100:.0f}% @ {tp1_pct*100:.1f}%+]",
                    'Signal Strength':   f"{pos['strength']}/5",
                    'Action':            'PARTIAL_CLOSE',
                    'Status':            'PARTIAL',
                })

                # Update position: raise SL to break-even, mark TP1 done
                pos['remaining_size'] = kept_size
                pos['tp1_triggered']  = True
                pos['sl_price']       = entry   # break-even SL
                pos['partial_rows']   = partial_rows
                executed_sell_mask[i] = True

            # --- Technical Sell Signal (T+2 rule applied) ---
            elif sell_arr[i] and bars_held >= T2_MIN_BARS:
                pnl_tech = (close - entry) / entry

                chunks = partial_rows + [{
                    'pnl': pnl_tech, 'weight': remaining,
                    'label': f"{sell_reason or 'Tech Exit'} {pnl_tech:+.1%} ({remaining*100:.0f}%)"
                }]
                w_pnl, summary = _calc_weighted_pnl(chunks)
                dur = bars_held

                all_log_rows.append({
                    'Entry Date':        pos['entry_date'],
                    'Exit Date':         date,
                    'Entry Price':       round(entry, 2),
                    'Exit Price':        round(close, 2),
                    'PnL %':             w_pnl,
                    'Reason / Triggers': pos['entry_reason'],
                    'Exit Reason':       f"Full Exit [{summary} → Weighted: {w_pnl:+.1%}] (Bars: {dur})",
                    'Signal Strength':   f"{pos['strength']}/5",
                    'Action':            'FULL_CLOSE',
                    'Status':            'CLOSED',
                })
                executed_sell_mask[i] = True
                closed_this_bar = True

            if not closed_this_bar:
                still_open.append(pos)

        active_trades = still_open

        # ── Open NEW position if BUY signal and slots available ───────
        if buy_arr[i] and len(active_trades) < max_concurrent:
            active_trades.append({
                'entry_price':    close,
                'entry_idx':      i,
                'entry_date':     date,
                'entry_reason':   buy_reason_arr[i],
                'strength':       int(strength_arr[i]),
                'remaining_size': 1.0,
                'tp1_triggered':  False,
                'sl_price':       close * (1 - sl_pct),
                'partial_rows':   [],
            })
            executed_buy_mask[i] = True

    # ── Mark-to-market: flush all remaining open positions ────────────
    last_close = close_arr[-1]
    last_date  = idx_arr[-1]
    for pos in active_trades:
        entry     = pos['entry_price']
        remaining = pos['remaining_size']
        bars_held = len(df) - 1 - pos['entry_idx']
        partial_rows = pos['partial_rows']

        pnl_mtm = (last_close - entry) / entry
        chunks  = partial_rows + [{
            'pnl': pnl_mtm, 'weight': remaining,
            'label': f"MTM {pnl_mtm:+.1%} ({remaining*100:.0f}%)"
        }]
        w_pnl, summary = _calc_weighted_pnl(chunks)

        all_log_rows.append({
            'Entry Date':        pos['entry_date'],
            'Exit Date':         pd.NaT,
            'Entry Price':       round(entry, 2),
            'Exit Price':        round(last_close, 2),
            'PnL %':             w_pnl,
            'Reason / Triggers': pos['entry_reason'],
            'Exit Reason':       f"Open [{summary}]",
            'Signal Strength':   f"{pos['strength']}/5",
            'Action':            'OPEN',
            'Status':            'OPEN',
        })

    df['Executed_Buy']  = executed_buy_mask
    df['Executed_Sell'] = executed_sell_mask
    return df, pd.DataFrame(all_log_rows)


def _calc_weighted_pnl(chunks: list) -> tuple:
    """Helper: compute weighted average PnL from a list of {pnl, weight, label} dicts.
    Returns (weighted_pnl_float, human_readable_summary_string).
    """
    total_weight = sum(c['weight'] for c in chunks)
    if total_weight == 0:
        return 0.0, ""
    w_pnl   = sum(c['pnl'] * c['weight'] for c in chunks) / total_weight
    summary = " | ".join(c['label'] for c in chunks)
    return w_pnl, summary

# ==========================================
# MODULE 3: UI ARCHITECTURE (Fragmented)
# ==========================================
@st.fragment
def render_dashboard_fragment():
    """
    Highly interactive fragment. Only this component re-renders when 
    users adjust sidebar sliders, preventing complete script re-execution.
    """
    if st.session_state.raw_data.empty:
        st.info("👈 Please fetch stock data from the sidebar to begin.")
        return
        
    if not st.session_state.is_real_data:
        st.warning(f"Using synthetic sample data — {st.session_state.data_err_msg}")

    # --- SIDEBAR PARAMETERS ---
    st.sidebar.markdown("---")
    st.sidebar.header("⚙️ 3-Tier Strategy Engine")
    
    with st.sidebar.expander("Tier 1: Market Regime (BB)", expanded=True):
        p_bb_win = st.number_input("BB Window", 10, 50, 20)
        p_bb_std = st.number_input("BB Std Dev", 1.0, 3.0, 2.0, step=0.1)
        p_sqz = st.slider("Squeeze Threshold", 0.01, 0.20, 0.05, 0.01)
        
    with st.sidebar.expander("Tier 2: Trigger (RSI & MACD)", expanded=True):
        p_rsi_win = st.number_input("RSI Window", 5, 50, 14)
        p_rsi_os = st.slider("RSI Oversold Level", 10, 50, 30)
        p_rsi_ob = st.slider("RSI Overbought Level", 50, 90, 70)
        p_macd_f = st.number_input("MACD Fast", 5, 50, 12)
        p_macd_s = st.number_input("MACD Slow", 10, 100, 26)
        p_macd_sig = st.number_input("MACD Signal", 3, 50, 9)
        
    with st.sidebar.expander("Tier 3: Volume Confirmation", expanded=True):
        p_vol_win = st.number_input("Vol MA Window", 5, 50, 20)
        p_vol_mult = st.slider("Volume Multiplier", 1.0, 5.0, 1.5, 0.1)

    st.sidebar.markdown("---")
    st.sidebar.header("🚀 Dual-Mode Entry Engine")
    p_enable_breakout = st.sidebar.toggle("Enable Momentum Breakout Mode", value=True)

    st.sidebar.markdown("---")
    st.sidebar.header("🟢 Mean Reversion Settings")
    with st.sidebar.expander("MR Parameters", expanded=True):
        p_mr_vol_mult = st.slider("MR Volume Multiplier", 1.0, 5.0, 1.5, 0.1,
            help="Green-candle volume must exceed this multiple of Vol_MA to confirm a Mean Reversion entry.")
        p_mr_rsi_os   = st.slider("MR RSI Oversold Threshold", 10, 50, 30, 1,
            help="RSI must be below this level to qualify as oversold for Mean Reversion.")
        p_buy_thresh  = st.slider("MR Score Threshold (Out of 6)", 1, 6, 4,
            help="Conditions counted: BB Lower, RSI OS, MACD\u2191(2b), RSI Div, MACD Div, EMA Align. (Volume gate mandatory).")

    st.sidebar.markdown("---")
    st.sidebar.header("🟠 Momentum Breakout Settings")
    if p_enable_breakout:
        with st.sidebar.expander("BO Parameters", expanded=True):
            p_bo_vol_mult   = st.slider("BO Volume Multiplier", 1.0, 5.0, 2.0, 0.1,
                help="Green-candle volume must exceed this multiple of Vol_MA to confirm a Breakout entry.")
            p_bo_rsi_thresh = st.slider("BO RSI Momentum Threshold", 40, 70, 50, 1,
                help="RSI must be above this level and rising to confirm Breakout momentum.")
            p_breakout_thresh = st.slider("BO Score Threshold (Out of 6)", 1, 6, 4,
                help="Conditions counted: BB Squeeze, BB Breakout, RSI Momentum, RSI Div, MACD Div, MACD Expansion. (Volume gate mandatory).")
    else:
        p_bo_vol_mult     = 2.0
        p_bo_rsi_thresh   = 50
        p_breakout_thresh = 4

    st.sidebar.markdown("---")
    st.sidebar.header("🎯 Strategy Execution")
    p_sell_thresh = st.sidebar.slider("Sell Score Threshold (Out of 5)", 1, 5, 3,
        help="Conditions counted: BB Upper, RSI OB, MACD\u2193, RSI Bear Div, MACD Bear Div. (Red vol gate mandatory).")

    st.sidebar.markdown("---")
    st.sidebar.header("📊 Portfolio & Risk Management")
    with st.sidebar.expander("🔒 Position Sizing & Pyramiding", expanded=True):
        p_max_concurrent = st.slider("Max Concurrent Trades", 1, 10, 3,
            help="Maximum number of independent positions that can be open simultaneously.")
        p_sl_pct  = st.slider("Stop-Loss (%)", 1.0, 20.0, 5.0, 0.5,
            help="Hard stop-loss as % below entry price. Moves to break-even after TP1 hit.")
        p_tp1_pct = st.slider("TP1 Target (%)", 1.0, 30.0, 8.0, 0.5,
            help="Price target for Partial Take-Profit 1 (% above entry price).")
        p_tp1_ratio = st.slider("TP1 Sell Ratio (%)", 10.0, 90.0, 50.0, 5.0,
            help="Percentage of position to close at TP1. Remainder rides with break-even SL.")

    params = {
        'bb_win': int(p_bb_win), 'bb_std': float(p_bb_std), 'sqz_thresh': float(p_sqz),
        'rsi_win': int(p_rsi_win), 'rsi_os': float(p_mr_rsi_os), 'rsi_ob': float(p_rsi_ob),
        'macd_fast': int(p_macd_f), 'macd_slow': int(p_macd_s), 'macd_sig': int(p_macd_sig),
        'vol_win': int(p_vol_win), 'vol_mult': float(p_mr_vol_mult),
        # Isolated MR parameters
        'mr_vol_mult':  float(p_mr_vol_mult),
        'mr_rsi_os':    float(p_mr_rsi_os),
        'buy_threshold': int(p_buy_thresh),
        # Isolated BO parameters
        'enable_breakout':     p_enable_breakout,
        'bo_vol_mult':         float(p_bo_vol_mult),
        'bo_rsi_thresh':       int(p_bo_rsi_thresh),
        'breakout_threshold':  int(p_breakout_thresh),
        # Sell
        'sell_threshold': int(p_sell_thresh),
        # Portfolio
        'max_concurrent': int(p_max_concurrent),
        'sl_pct':         float(p_sl_pct),
        'tp1_pct':        float(p_tp1_pct),
        'tp1_ratio':      float(p_tp1_ratio),
    }

    # Execute Strategy Core (In-Memory)
    df_calc = calculate_indicators(st.session_state.raw_data, params)
    df_res, df_trades = generate_signals_and_backtest(df_calc, params)
    
    st.caption(f"Showing analysis for **{st.session_state.current_symbol}** based on currently tuned parameters.")

    # ---------------------------------
    # AREA 1: KPI CARDS
    # ---------------------------------
    st.subheader("📊 Performance KPIs")
    kpi1, kpi2, kpi3, kpi4, kpi5 = st.columns(5)

    full_closed  = df_trades[df_trades['Action'] == 'FULL_CLOSE'] if not df_trades.empty else pd.DataFrame()
    partial_rows = df_trades[df_trades['Action'] == 'PARTIAL_CLOSE'] if not df_trades.empty else pd.DataFrame()

    if not full_closed.empty:
        wins       = len(full_closed[full_closed['PnL %'] > 0])
        total_fc   = len(full_closed)
        win_rate   = wins / total_fc if total_fc > 0 else 0

        avg_win  = full_closed[full_closed['PnL %'] > 0]['PnL %'].mean()
        avg_loss = abs(full_closed[full_closed['PnL %'] <= 0]['PnL %'].mean())
        avg_win  = avg_win  if pd.notna(avg_win)  else 0
        avg_loss = avg_loss if pd.notna(avg_loss) else 0
        rr_ratio = (avg_win / avg_loss) if avg_loss > 0 else float('nan')

        capital = 1_000_000_000
        equity_curve = [capital]
        for _, trade in full_closed.iterrows():
            capital = capital * (1 + trade['PnL %'])
            equity_curve.append(capital)
        total_return = (equity_curve[-1] / 1_000_000_000) - 1

        eq_series = pd.Series(equity_curve)
        peak   = eq_series.cummax()
        max_dd = ((eq_series - peak) / peak).min() if len(eq_series) > 1 else 0
    else:
        win_rate, rr_ratio, total_return, max_dd = 0, 0, 0, 0
        total_fc = 0

    kpi1.metric("Win Rate",      f"{win_rate:.1%}")
    kpi2.metric("R:R Ratio",     f"{rr_ratio:.2f}:1" if pd.notna(rr_ratio) else "N/A")
    kpi3.metric("Total Return",  f"{total_return:.2%}")
    kpi4.metric("Max Drawdown",  f"{max_dd:.2%}")
    kpi5.metric("Partial TPs",   f"{len(partial_rows)}")

    # ---------------------------------
    # AREA 2: SYNCHRONIZED CHARTS
    # ---------------------------------
    st.subheader("📉 Technical Analysis & Signals")
    
    fig = make_subplots(
        rows=4, cols=1, shared_xaxes=True,
        vertical_spacing=0.03, row_heights=[0.5, 0.15, 0.15, 0.2],
        subplot_titles=("Price & Bollinger Bands", "Volume & MA", "MACD", "RSI")
    )

    # Subplot 1: Price & Bollinger Bands
    fig.add_trace(
        go.Candlestick(
            x=df_res.index, open=df_res['open'], high=df_res['high'], 
            low=df_res['low'], close=df_res['close'], name='Price'
        ), row=1, col=1
    )
    fig.add_trace(go.Scatter(x=df_res.index, y=df_res['BB_Up'], line=dict(color='rgba(169,169,169,0.5)', dash='dash'), name='Upper BB'), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_res.index, y=df_res['BB_Low'], line=dict(color='rgba(169,169,169,0.5)', dash='dash'), name='Lower BB', fill='tonexty', fillcolor='rgba(169,169,169,0.1)'), row=1, col=1)

    # Price_EMA20 & Price_MA50 — Market Regime Traffic Light
    fig.add_trace(go.Scatter(
        x=df_res.index, y=df_res['Price_EMA20'],
        line=dict(color='#29B6F6', width=1.5),   # sky blue — fast EMA
        name='EMA20'
    ), row=1, col=1)
    fig.add_trace(go.Scatter(
        x=df_res.index, y=df_res['Price_MA50'],
        line=dict(color='#FFA726', width=1.5),   # amber — slow SMA
        name='MA50'
    ), row=1, col=1)

    # Buy/Sell Markers (Only plot executed trades, not every signal)
    buys = df_res[df_res['Executed_Buy']]
    sells = df_res[df_res['Executed_Sell']]
    
    fig.add_trace(go.Scatter(
        x=buys.index, y=buys['low']*0.98, mode='markers', 
        marker=dict(color='#00C853', size=12, symbol='triangle-up', line=dict(width=1, color='white')), 
        name='Buy Signal'
    ), row=1, col=1)
    
    fig.add_trace(go.Scatter(
        x=sells.index, y=sells['high']*1.02, mode='markers', 
        marker=dict(color='#FF3D57', size=12, symbol='triangle-down', line=dict(width=1, color='white')), 
        name='Sell Signal'
    ), row=1, col=1)

    # Subplot 2: Volume & MA
    # Render Green and Red volume as separate bar traces for clean color split
    fig.add_trace(go.Bar(
        x=df_res.index, y=df_res['Vol_Green'],
        marker_color='#26A69A', name='Green Vol (Buy)', opacity=0.85
    ), row=2, col=1)
    fig.add_trace(go.Bar(
        x=df_res.index, y=df_res['Vol_Red'],
        marker_color='#EF5350', name='Red Vol (Sell)', opacity=0.85
    ), row=2, col=1)
    fig.add_trace(go.Scatter(x=df_res.index, y=df_res['Vol_MA'], line=dict(color='#FFCA28', width=2), name='Vol MA'), row=2, col=1)

    # Subplot 3: MACD
    macd_colors = ['#26A69A' if val >=0 else '#EF5350' for val in df_res['MACD_Hist']]
    fig.add_trace(go.Bar(x=df_res.index, y=df_res['MACD_Hist'], marker_color=macd_colors, name='MACD Hist', opacity=0.7), row=3, col=1)
    fig.add_trace(go.Scatter(x=df_res.index, y=df_res['MACD'], line=dict(color='#2962FF'), name='MACD Line'), row=3, col=1)
    fig.add_trace(go.Scatter(x=df_res.index, y=df_res['MACD_Signal'], line=dict(color='#FF6D00'), name='Signal Line'), row=3, col=1)

    # MACD Divergence Markers
    bull_macd_div = df_res[df_res['Bull_Div_MACD']]
    bear_macd_div = df_res[df_res['Bear_Div_MACD']]
    fig.add_trace(go.Scatter(
        x=bull_macd_div.index, y=bull_macd_div['MACD_Hist'], mode='markers', 
        marker=dict(color='#00C853', size=8, symbol='triangle-up', line=dict(width=1, color='white')), 
        name='Bull MACD Div'
    ), row=3, col=1)
    fig.add_trace(go.Scatter(
        x=bear_macd_div.index, y=bear_macd_div['MACD_Hist'], mode='markers', 
        marker=dict(color='#FF3D57', size=8, symbol='triangle-down', line=dict(width=1, color='white')), 
        name='Bear MACD Div'
    ), row=3, col=1)

    # Subplot 4: RSI
    fig.add_trace(go.Scatter(x=df_res.index, y=df_res['RSI'], line=dict(color='#7B61FF'), name='RSI'), row=4, col=1)
    fig.add_hline(y=p_rsi_ob, line_dash="dash", line_color="#EF5350", opacity=0.6, row=4, col=1, annotation_text=f"OB {p_rsi_ob}")
    fig.add_hline(y=p_rsi_os, line_dash="dash", line_color="#26A69A", opacity=0.6, row=4, col=1, annotation_text=f"OS {p_rsi_os}")

    # RSI Divergence Markers
    bull_rsi_div = df_res[df_res['Bull_Div_RSI']]
    bear_rsi_div = df_res[df_res['Bear_Div_RSI']]
    fig.add_trace(go.Scatter(
        x=bull_rsi_div.index, y=bull_rsi_div['RSI'], mode='markers', 
        marker=dict(color='#00C853', size=8, symbol='triangle-up', line=dict(width=1, color='white')), 
        name='Bull RSI Div'
    ), row=4, col=1)
    fig.add_trace(go.Scatter(
        x=bear_rsi_div.index, y=bear_rsi_div['RSI'], mode='markers', 
        marker=dict(color='#FF3D57', size=8, symbol='triangle-down', line=dict(width=1, color='white')), 
        name='Bear RSI Div'
    ), row=4, col=1)

    # Layout Aesthetics
    fig.update_layout(
        height=950, 
        template='plotly_dark', 
        showlegend=False, 
        margin=dict(l=10, r=10, t=30, b=10),
        hovermode="x unified",
        dragmode="zoom"
    )
    fig.update_xaxes(
        rangeslider_visible=False, 
        rangebreaks=[dict(bounds=["sat", "mon"])] # Hide weekends, leave holiday gaps
    )
    st.plotly_chart(fig, use_container_width=True, theme=None, config={"scrollZoom": True})

    st.divider()

    # ---------------------------------
    # AREA 3: TRADE LOG  (v2.03 — Pyramiding Engine)
    # ---------------------------------
    st.subheader("📋 Historical Trade Log")
    if not df_trades.empty:
        df_display = df_trades.copy()

        # ── Format timestamps ──────────────────────────────────────────
        for col in ('Entry Date', 'Exit Date'):
            if col in df_display.columns:
                df_display[col] = pd.to_datetime(
                    df_display[col], errors='coerce'
                ).dt.strftime('%Y-%m-%d').fillna('—')

        # ── Row-level Pandas Styler ───────────────────────────────────
        def _row_style(row):
            action = row.get('Action', '')
            pnl    = row.get('PnL %', 0)
            if action == 'PARTIAL_CLOSE':
                return ['background-color: rgba(255,202,40,0.18)'] * len(row)  # gold
            if action == 'FULL_CLOSE':
                color = 'rgba(38,166,154,0.15)' if (pd.notna(pnl) and pnl > 0) else 'rgba(239,83,80,0.15)'
                return [f'background-color: {color}'] * len(row)
            if action == 'OPEN':
                return ['background-color: rgba(123,97,255,0.12)'] * len(row)  # purple
            return [''] * len(row)

        fmt_dict = {'Entry Price': '{:.2f}', 'Exit Price': '{:.2f}'}
        if 'PnL %' in df_display.columns:
            fmt_dict['PnL %'] = '{:+.2%}'

        styled = (
            df_display.style
            .apply(_row_style, axis=1)
            .format(fmt_dict)
        )

        # ── Column config ──────────────────────────────────────────────
        col_cfg = {
            'Action': st.column_config.TextColumn(
                '🏷️ Action',
                help='PARTIAL_CLOSE=yellow | FULL_CLOSE=green/red | OPEN=purple'
            ),
            'PnL %': st.column_config.NumberColumn(
                'PnL %', format='percent', help='Weighted average PnL for this action'
            ),
            'Entry Price':  st.column_config.NumberColumn('Entry · Price', format='%.2f'),
            'Exit Price':   st.column_config.NumberColumn('Exit · Price',  format='%.2f'),
            'Entry Date':   st.column_config.TextColumn('Entry Date'),
            'Exit Date':    st.column_config.TextColumn('Exit Date'),
            'Reason / Triggers': st.column_config.TextColumn(
                '📌 Buy Triggers (Lý do)', width='large'
            ),
            'Exit Reason': st.column_config.TextColumn(
                '📤 Exit / Summary', width='large'
            ),
            'Signal Strength': st.column_config.TextColumn('💪 Strength'),
            'Status':          st.column_config.TextColumn('Status'),
        }

        st.dataframe(
            styled,
            use_container_width=True,
            hide_index=True,
            column_config=col_cfg,
            column_order=[
                'Action', 'Entry Date', 'Exit Date',
                'Entry Price', 'Exit Price', 'PnL %',
                'Reason / Triggers', 'Exit Reason',
                'Signal Strength', 'Status'
            ]
        )

        # ── Summary caption ────────────────────────────────────────────
        n_full    = len(df_display[df_display['Action'] == 'FULL_CLOSE'])
        n_partial = len(df_display[df_display['Action'] == 'PARTIAL_CLOSE'])
        n_open    = len(df_display[df_display['Action'] == 'OPEN'])
        st.caption(
            f"🟢 Full Closes: **{n_full}** &nbsp;&nbsp;🟡 Partial TPs: **{n_partial}** &nbsp;&nbsp;🔵 Open: **{n_open}**"
        )
    else:
        st.warning("No trades executed based on current strategic parameters.")

# ==========================================
# MAIN APP RUNNER
# ==========================================
def main():
    st.title("⚡ Quant Dashboard v2.0")
    st.caption("Advanced 3-Tier Strategy Engine with Lightning-Fast Streamlit Fragments")
    
    # Static Sidebar for Data Ingestion
    st.sidebar.header("📥 Data Ingestion")
    symbol = st.sidebar.text_input("Ticker Symbol", "FPT").strip().upper()
    default_start = date.today() - timedelta(days=365*2)
    start_date = st.sidebar.date_input("Start Date", default_start)
    end_date = st.sidebar.date_input("End Date", date.today())
    
    if st.sidebar.button("Fetch & Cache Data", type="primary", use_container_width=True):
        with st.spinner(f"Fetching {symbol} data..."):
            df, is_real, err_msg = fetch_historical_data(
                symbol, 
                start_date.strftime('%Y-%m-%d'), 
                end_date.strftime('%Y-%m-%d')
            )
            st.session_state.raw_data = df
            st.session_state.current_symbol = symbol
            st.session_state.is_real_data = is_real
            st.session_state.data_err_msg = err_msg
            if is_real:
                st.success("Data loaded successfully!")

    # Render dynamic Fragment
    render_dashboard_fragment()

if __name__ == "__main__":
    main()
