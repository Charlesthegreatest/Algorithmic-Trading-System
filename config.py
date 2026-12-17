"""
V-ALPHA Quantitative System (VN30 Pilot Edition) — Configuration & Ablation Controller.

Single source of truth for universe constituents, file paths, strategy parameters,
and cumulative 4-stage ablation benchmark presets.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Literal

# =============================================================================
# DIRECTORY & FILE PATHS
# =============================================================================
BASE_DIR: Path = Path(__file__).resolve().parent
DATA_DIR: Path = BASE_DIR / "data"
LOGS_DIR: Path = BASE_DIR / "logs"
BACKUPS_DIR: Path = BASE_DIR / "backups"
PARQUET_PATH: Path = DATA_DIR / "market_panel.parquet"
META_PATH: Path = DATA_DIR / "panel_meta.json"

# =============================================================================
# VN30 UNIVERSE & DATA SOURCES (VNSTOCK GEN 6)
# =============================================================================
VN30_INDEX_SYMBOL: str = "VN30"

# Official July-2026 HOSE VN30 constituents (verified live on dnse).
VN30_TICKERS: tuple[str, ...] = (
    "ACB", "BID", "BSR", "BVH", "CTG",
    "FPT", "GAS", "GVR", "HDB", "HPG",
    "MBB", "MCH", "MSN", "MWG", "POW",
    "SAB", "SSB", "SSI", "STB", "TCB",
    "TCX", "VCB", "VHM", "VIB", "VIC",
    "VJC", "VNM", "VPB", "VPL", "VRE",
)

# Gen 6 Open API source priority chain (only keyed sources are attempted).
DEFAULT_SOURCE_CHAIN: tuple[str, ...] = ("dnse", "ssi", "tcbs", "fhsc")

# =============================================================================
# DEFAULT STRATEGY MODULE FLAGS (MODULE-LEVEL EXPORTS)
# =============================================================================
USE_TIER1_REGIME: bool = True
USE_TIER2_RS_RANK: bool = False
USE_TIER3_SQUEEZE: bool = False
USE_FAST_BREAKEVEN: bool = False
USE_PYRAMIDING: bool = True
USE_PHASE4_TIGHTENING: bool = False

ExecutionMode = Literal["ATC_CLOSE", "NEXT_OPEN"]


@dataclass(frozen=True)
class VAlphaConfig:
    """Immutable, hashable configuration for V-ALPHA factor & portfolio engines."""

    # --- Capital, Risk & HOSE Microstructure ---
    initial_capital_vnd: float = 1_000_000_000.0
    max_position_pct: float = 0.20          # Caps Lot 1 allocation; pyramids scale on top once SL > WAC
    risk_per_trade_pct: float = 0.015       # 1.5% NAV risk per trade
    max_concurrent_positions: int = 5
    board_lot_size: int = 100               # HOSE board lot
    buy_fee_pct: float = 0.0015             # 0.15% brokerage buy fee
    sell_fee_pct: float = 0.0025            # 0.15% brokerage + 0.10% securities tax
    slippage_pct: float = 0.0020            # 0.20% slippage per side
    settlement_days: int = 2                # T+2.5: sellable at Close of T + 2
    execution_mode: ExecutionMode = "ATC_CLOSE"
    hose_limit_lock_threshold: float = 0.065  # Locked High==Low ceiling/floor guard

    # --- Ablation Toggles ---
    use_tier1_regime: bool = USE_TIER1_REGIME
    use_tier2_rs_rank: bool = USE_TIER2_RS_RANK
    use_tier3_squeeze: bool = USE_TIER3_SQUEEZE
    use_fast_breakeven: bool = USE_FAST_BREAKEVEN
    use_pyramiding: bool = USE_PYRAMIDING
    use_phase4_tightening: bool = USE_PHASE4_TIGHTENING

    # --- Tier 1: Market Regime & Adaptive Moving Average ---
    er_period: int = 10
    er_min: float = 0.30
    kama_fast: int = 2
    kama_slow: int = 30
    chop_period: int = 14
    chop_max: float = 52.0
    adx_period: int = 14
    adx_min: float = 20.0

    # --- Tier 2: Liquidity & Cross-Sectional RS ---
    liq_window: int = 20
    min_liquidity_vnd: float = 30_000_000_000.0  # 30B VND/day
    rs_short_window: int = 20
    rs_long_window: int = 40
    rs_top_n: int = 5

    # --- Tier 3: Volatility Contraction (Squeeze/VCP) & Release ---
    atr_period: int = 14
    atr_sma_period: int = 50
    atr_surge_mult: float = 1.2
    bb_period: int = 20
    bb_std: float = 2.0
    kc_period: int = 20
    kc_atr_mult: float = 1.5
    squeeze_window: int = 8
    squeeze_min_bars: int = 3
    vcp_window: int = 10
    vcp_range_ratio: float = 0.60
    vcp_vol_ratio: float = 0.50
    breakout_window: int = 20
    conviction_min: float = 0.65
    vol_surge_mult: float = 1.8

    # --- 4-Phase Monotonic Ratchet SL & Pyramiding ---
    m_phase1: float = 2.6
    m_phase2: float = 2.6
    m_phase3: float = 2.2
    m_phase4: float = 1.0
    breakeven_trigger_atr: float = 1.5
    breakeven_buffer_mult: float = 1.005
    pyramid_lot2_ratio: float = 0.50
    pyramid_lot3_ratio: float = 0.25
    pyramid_atr_buffer: float = 0.5
    pyramid_vol_mult: float = 1.2
    zscore_window: int = 20
    zscore_max: float = 2.0
    rsi_period: int = 14
    rsi_div_lookback: int = 14
    rsi_div_drop_min: float = 5.0

    # --- Data Ingestion & Backtest Window ---
    history_years: int = 5
    api_sleep_seconds: float = 0.5
    backtest_start: str | None = None
    backtest_end: str | None = None

    def validate(self) -> VAlphaConfig:
        """Validates critical numeric invariants."""
        if self.initial_capital_vnd <= 0:
            raise ValueError("initial_capital_vnd must be positive.")
        if not (0.0 < self.max_position_pct <= 1.0):
            raise ValueError("max_position_pct must be in (0, 1].")
        if not (0.0 < self.risk_per_trade_pct <= 0.25):
            raise ValueError("risk_per_trade_pct must be in (0, 0.25].")
        if self.max_concurrent_positions < 1:
            raise ValueError("max_concurrent_positions must be >= 1.")
        if self.board_lot_size < 1:
            raise ValueError("board_lot_size must be >= 1.")
        if self.execution_mode not in ("ATC_CLOSE", "NEXT_OPEN"):
            raise ValueError(f"Unsupported execution_mode: {self.execution_mode}")
        return self


def build_ablation_configs(base: VAlphaConfig) -> list[tuple[str, VAlphaConfig]]:
    """Builds the 4 cumulative ablation benchmark configurations from a base config."""
    stage1 = replace(
        base,
        use_tier1_regime=False,
        use_tier2_rs_rank=False,
        use_tier3_squeeze=False,
        use_fast_breakeven=False,
        use_pyramiding=False,
        use_phase4_tightening=False,
    )
    stage2 = replace(
        stage1,
        use_tier2_rs_rank=True,
    )
    stage3 = replace(
        stage2,
        use_tier3_squeeze=True,
    )
    stage4 = replace(
        base,
        use_tier1_regime=True,
        use_tier2_rs_rank=True,
        use_tier3_squeeze=True,
        use_fast_breakeven=True,
        use_pyramiding=True,
        use_phase4_tightening=True,
    )
    return [
        ("Stage 1: Base Breakout + Ratchet SL", stage1),
        ("Stage 2: + Tier 2 (Liq & Top 5 RS)", stage2),
        ("Stage 3: + Tier 3 (Squeeze/VCP)", stage3),
        ("Stage 4: Full V-ALPHA", stage4),
    ]
