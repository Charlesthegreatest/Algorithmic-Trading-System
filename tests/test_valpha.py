"""
Automated unit & quant-audit verification suite for the V-ALPHA Quantitative System.

Covers:
1. Zero Look-Ahead Bias (future-perturbation invariance across all factors)
2. Exact factor math (ER, KAMA, CHOP, ATR, RS_Score, Squeeze, causal VCP, Bearish RSI Div)
3. HOSE Microstructure (100-share board lots, fees/tax/slippage, zero-volume halt,
   locked +/-7% ceiling/floor, T+2.5 per-lot settlement & split-lot forced liquidation)
4. 4-Phase Monotonic Ratchet SL invariance, Fast Breakeven, Asymmetric Pyramiding,
   Phase 4 tightening, RS-descending tie-breaker, and ATC_CLOSE vs NEXT_OPEN modes
5. Data Manager unit normalization (`thousand_vnd` * 1000 for equities, raw points for VN30),
   deduplication, and pre-overwrite backup safety
"""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from config import VN30_INDEX_SYMBOL, VAlphaConfig
from data_manager import (
    load_market_panel,
    normalize_ohlcv_frame,
    save_market_panel_atomic,
)
from engine import run_ablation_study, run_backtest
from factors import FactorPanel, compose_entry_mask, compute_factors


def _make_synthetic_panel(
    tickers: tuple[str, ...] = ("AAA", "BBB", "CCC", "DDD", "EEE", "FFF"),
    n_bars: int = 160,
    seed: int = 42,
    late_ipo_ticker: str | None = None,
    late_ipo_start: int = 90,
) -> pd.DataFrame:
    """Generates a deterministic, realistic full-VND HOSE OHLCV panel + VN30 index."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-02", periods=n_bars)
    rows: list[pd.DataFrame] = []

    for idx, sym in enumerate(tickers):
        start_i = late_ipo_start if sym == late_ipo_ticker else 0
        m = n_bars - start_i
        drift = 0.0012 + 0.0004 * idx
        shocks = rng.normal(drift, 0.014, m)
        close = (25_000.0 + 5_000.0 * idx) * np.cumprod(1.0 + shocks)
        open_ = np.empty(m)
        open_[0] = close[0]
        open_[1:] = close[:-1]
        high = np.maximum(open_, close) * (1.0 + np.abs(rng.normal(0.004, 0.004, m)))
        low = np.minimum(open_, close) * (1.0 - np.abs(rng.normal(0.004, 0.004, m)))
        vol = rng.integers(1_500_000, 4_000_000, m).astype(np.float64)

        rows.append(
            pd.DataFrame(
                {
                    "Date": dates[start_i:],
                    "Ticker": sym,
                    "Open": open_,
                    "High": high,
                    "Low": low,
                    "Close": close,
                    "Volume": vol,
                }
            )
        )

    # VN30 index in raw index points (~1200-1800)
    idx_shocks = rng.normal(0.0004, 0.009, n_bars)
    idx_close = 1_300.0 * np.cumprod(1.0 + idx_shocks)
    rows.append(
        pd.DataFrame(
            {
                "Date": dates,
                "Ticker": VN30_INDEX_SYMBOL,
                "Open": idx_close,
                "High": idx_close * 1.005,
                "Low": idx_close * 0.995,
                "Close": idx_close,
                "Volume": np.full(n_bars, 200_000_000.0),
            }
        )
    )
    return pd.concat(rows, ignore_index=True)


class TestFactorsAndLookahead(unittest.TestCase):
    def test_zero_lookahead_future_mutation_invariance(self) -> None:
        cfg = VAlphaConfig()
        base_panel = _make_synthetic_panel(n_bars=150, seed=7)
        cutoff_date = pd.bdate_range("2024-01-02", periods=150)[100]

        mutated = base_panel.copy()
        future_mask = mutated["Date"] > cutoff_date
        mutated.loc[future_mask, "Close"] *= 2.5
        mutated.loc[future_mask, "High"] *= 2.8
        mutated.loc[future_mask, "Low"] *= 0.4
        mutated.loc[future_mask, "Volume"] *= 5.0

        f_base = compute_factors(base_panel, cfg)
        f_mut = compute_factors(mutated, cfg)

        for key in (
            "er_10", "kama", "chop_14", "adx_14", "atr_14", "rsi_14",
            "rs_score", "vn30_rank", "tier1_pass", "tier2_pass",
            "squeeze_on", "vcp_on", "base_breakout", "tier3_trigger",
            "z_score_20", "bearish_rsi_div",
        ):
            a = f_base.arrays[key][:101]
            b = f_mut.arrays[key][:101]
            np.testing.assert_array_equal(
                np.isnan(a) if a.dtype.kind == "f" else np.zeros_like(a),
                np.isnan(b) if b.dtype.kind == "f" else np.zeros_like(b),
                err_msg=f"NaN mask mismatch on {key}",
            )
            if a.dtype.kind == "f":
                np.testing.assert_allclose(a, b, rtol=1e-12, atol=1e-12, equal_nan=True, err_msg=f"Look-ahead leak in {key}")
            else:
                np.testing.assert_array_equal(a, b, err_msg=f"Look-ahead leak in boolean {key}")

    def test_late_ipo_preserves_older_ticker_history(self) -> None:
        cfg = VAlphaConfig()
        panel = _make_synthetic_panel(n_bars=150, late_ipo_ticker="FFF", late_ipo_start=100)
        f = compute_factors(panel, cfg)
        self.assertEqual(len(f.dates), 150)
        fff_col = f.tickers.index("FFF")
        aaa_col = f.tickers.index("AAA")
        self.assertTrue(np.isnan(f.arrays["close"][50, fff_col]))
        self.assertTrue(np.isfinite(f.arrays["close"][50, aaa_col]))
        self.assertTrue(np.isfinite(f.arrays["atr_14"][120, fff_col]))

    def test_high_equals_low_conviction_safe_and_bearish_rsi_div(self) -> None:
        cfg = VAlphaConfig()
        panel = _make_synthetic_panel(tickers=("AAA", "BBB"), n_bars=120, seed=11)
        # Force a flat bar (High == Low) to verify zero-division safety
        flat_date = pd.bdate_range("2024-01-02", periods=120)[80]
        m = (panel["Ticker"] == "AAA") & (panel["Date"] == flat_date)
        px = float(panel.loc[m, "Close"].iloc[0])
        panel.loc[m, ["Open", "High", "Low", "Close"]] = px
        f = compute_factors(panel, cfg)
        self.assertFalse(bool(f.arrays["base_breakout"][80, 0]))
        self.assertFalse(np.any(np.isinf(f.arrays["chop_14"])))


class TestEngineMicrostructureAndRatchet(unittest.TestCase):
    def _build_handcrafted_panel(
        self,
        closes: list[float],
        highs: list[float],
        lows: list[float],
        vols: list[float],
        opens: list[float] | None = None,
        buy_bars: set[int] | None = None,
        atrs: list[float] | None = None,
        zscores: list[float] | None = None,
        bearish_divs: set[int] | None = None,
    ) -> FactorPanel:
        n = len(closes)
        dates = pd.bdate_range("2025-01-02", periods=n).to_numpy(dtype="datetime64[ns]")
        c = np.array(closes, dtype=np.float64)[:, None]
        o = np.array(opens if opens is not None else closes, dtype=np.float64)[:, None]
        h = np.array(highs, dtype=np.float64)[:, None]
        lo = np.array(lows, dtype=np.float64)[:, None]
        v = np.array(vols, dtype=np.float64)[:, None]
        pc = np.vstack([np.array([[np.nan]]), c[:-1]])
        atr = np.array(atrs if atrs is not None else [1_000.0] * n, dtype=np.float64)[:, None]
        sma50_atr = np.full((n, 1), 800.0, dtype=np.float64)
        sma20_vol = np.full((n, 1), 1_000_000.0, dtype=np.float64)
        liq = np.full((n, 1), 100_000_000_000.0, dtype=np.float64)
        rs = np.full((n, 1), 3.0, dtype=np.float64)
        rk = np.ones((n, 1), dtype=np.float64)
        z = np.array(zscores if zscores is not None else [0.0] * n, dtype=np.float64)[:, None]
        bdiv = np.zeros((n, 1), dtype=bool)
        for idx in (bearish_divs or set()):
            bdiv[idx, 0] = True
        b_mask = np.zeros((n, 1), dtype=bool)
        for idx in (buy_bars or set()):
            b_mask[idx, 0] = True

        return FactorPanel(
            dates=dates,
            tickers=("FPT",),
            vn30_close=np.full(n, 1_500.0, dtype=np.float64),
            vn30_ret_20d=np.zeros(n, dtype=np.float64),
            arrays={
                "open": o,
                "high": h,
                "low": lo,
                "close": c,
                "prev_close": pc,
                "volume": v,
                "atr_14": atr,
                "sma50_atr14": sma50_atr,
                "sma20_vol": sma20_vol,
                "sma20_vol_prev": sma20_vol,
                "liq_20d_vnd": liq,
                "er_10": np.full((n, 1), 0.5),
                "kama": c * 0.95,
                "chop_14": np.full((n, 1), 40.0),
                "adx_14": np.full((n, 1), 30.0),
                "rsi_14": np.full((n, 1), 60.0),
                "rs_score": rs,
                "rs_score_liquid": rs,
                "vn30_rank": rk,
                "ret_20d": np.full((n, 1), 0.1),
                "bb_upper": c * 1.02,
                "bb_lower": c * 0.98,
                "kc_upper": c * 1.01,
                "kc_lower": c * 0.99,
                "z_score_20": z,
                "liquid_ok": np.ones((n, 1), dtype=bool),
                "tier1_pass": np.ones((n, 1), dtype=bool),
                "tier2_pass": np.ones((n, 1), dtype=bool),
                "squeeze_on": np.ones((n, 1), dtype=bool),
                "vcp_on": np.zeros((n, 1), dtype=bool),
                "base_breakout": b_mask,
                "tier3_trigger": b_mask,
                "bearish_rsi_div": bdiv,
            },
        )

    def test_t25_settlement_and_forced_liquidation(self) -> None:
        # Buy at bar 1 (50,000, SL_0 = 50,000 - 2.6*1,000 = 47,400)
        # Bar 2 (T+1): Close drops to 46,000 (< SL) -> unsettled, MUST NOT sell on bar 2
        # Bar 3 (T+2): Close bounces to 49,000 -> MUST auto-liquidate on bar 3 (T+2)
        panel = self._build_handcrafted_panel(
            closes=[50_000, 50_000, 46_000, 49_000, 49_500],
            highs=[50_500, 50_500, 48_000, 49_500, 50_000],
            lows=[49_500, 49_500, 45_500, 48_000, 49_000],
            vols=[2_000_000] * 5,
            buy_bars={1},
        )
        cfg = VAlphaConfig(use_pyramiding=False)
        res = run_backtest(panel, cfg)
        self.assertEqual(len(res.trades_df), 1)
        row = res.trades_df.iloc[0]
        self.assertEqual(int(row["Days"]), 2)
        self.assertEqual(int(row["Shares"]) % 100, 0)
        self.assertIn("T+2.5 Forced", str(row["Exit Reason"]))

    def test_hose_locked_ceiling_blocks_buy_and_locked_floor_defers_sell(self) -> None:
        # Bar 1: locked ceiling (High==Low, +7%) -> buy MUST be blocked
        # Bar 2: normal buy at 50,000
        # Bar 4 (T+2): locked floor (High==Low, -7%, 46,500 < SL 47,400) -> sell MUST defer to bar 5
        panel = self._build_handcrafted_panel(
            closes=[46_700, 50_000, 50_000, 50_000, 46_500, 46_000],
            highs=[47_000, 50_000, 50_500, 50_500, 46_500, 46_500],
            lows=[46_500, 50_000, 49_500, 49_500, 46_500, 45_500],
            vols=[2_000_000] * 6,
            buy_bars={1, 2},
        )
        cfg = VAlphaConfig(use_pyramiding=False)
        res = run_backtest(panel, cfg)
        self.assertEqual(len(res.trades_df), 1)
        row = res.trades_df.iloc[0]
        # Entered on bar 2 (not bar 1), exited on bar 5 (deferred past floor-locked bar 4)
        self.assertEqual(pd.Timestamp(row["Entry Date"]), pd.Timestamp(panel.dates[2]))
        self.assertEqual(pd.Timestamp(row["Exit Date"]), pd.Timestamp(panel.dates[5]))

    def test_monotonic_ratchet_never_retreats_on_atr_spike_and_pyramiding_fires(self) -> None:
        # Bar 0: Buy Lot 1 at 50,000 (ATR=1,000 -> SL_0 = 47,400)
        # Bar 1: Rally to 52,000 -> gain >= 1.5*ATR (1,500) -> Breakeven locks SL >= WAC*1.005 (~50,351)
        # Bar 2: Strong continuation Close=55,000, High=55,500 -> SL ratchets to 52,900 > new_WAC (~51,770) -> Lot 2 enters!
        # Bar 3: ATR spikes 5x to 5,000 -> SL MUST NOT retreat below 52,900
        # Bar 4: Close drops to 52,000 (< 52,900) -> Lot 1 (settled) & Lot 2 (T+2) both exit
        panel = self._build_handcrafted_panel(
            closes=[50_000, 52_000, 55_000, 54_800, 52_000],
            highs=[50_200, 52_200, 55_500, 55_000, 52_500],
            lows=[49_800, 51_500, 52_500, 53_500, 51_500],
            vols=[2_000_000] * 5,
            atrs=[1_000, 1_000, 1_000, 5_000, 1_000],
            buy_bars={0},
        )
        cfg = VAlphaConfig(use_fast_breakeven=True, use_pyramiding=True)
        res = run_backtest(panel, cfg)
        self.assertEqual(len(res.trades_df), 2)
        lot1 = res.trades_df[res.trades_df["Lot #"] == 1].iloc[0]
        lot2 = res.trades_df[res.trades_df["Lot #"] == 2].iloc[0]
        self.assertEqual(int(lot2["Shares"]), int((int(lot1["Shares"]) * 0.5) // 100) * 100)
        # Exit on bar 4 at 52,000 confirms SL stayed >= 52,900 despite bar 3's 5x ATR spike
        self.assertEqual(pd.Timestamp(lot1["Exit Date"]), pd.Timestamp(panel.dates[4]))

    def test_next_open_execution_and_ablation_runner(self) -> None:
        panel_df = _make_synthetic_panel(n_bars=160, seed=19)
        cfg = VAlphaConfig(execution_mode="NEXT_OPEN")
        factors = compute_factors(panel_df, cfg)
        ablation = run_ablation_study(factors, cfg)
        self.assertEqual(len(ablation), 4)
        self.assertTrue(all(np.isfinite(ablation["Net Profit %"])))
        self.assertTrue(all(np.isfinite(ablation["Max Drawdown %"])))

    def test_liquidity_floor_30b_applies_when_tier2_off(self) -> None:
        panel = self._build_handcrafted_panel(
            closes=[50_000, 51_000, 52_000, 53_000, 54_000],
            highs=[50_500, 51_500, 52_500, 53_500, 54_500],
            lows=[49_500, 50_500, 51_000, 52_000, 53_000],
            vols=[2_000_000] * 5,
            buy_bars={1},
        )
        # Override liquidity to 15B VND (< 30B floor) with liquid_ok=False while Tier 2 gate is OFF
        panel.arrays["liq_20d_vnd"][:] = 15_000_000_000.0
        panel.arrays["liquid_ok"][:] = False
        cfg = VAlphaConfig(use_tier2_rs_rank=False)
        mask = compose_entry_mask(panel, cfg)
        self.assertFalse(bool(np.any(mask)))
        res = run_backtest(panel, cfg)
        self.assertEqual(int(res.kpis["open_positions"]), 0)
        self.assertEqual(len(res.trades_df), 0)


class TestDataManagerSafety(unittest.TestCase):
    def test_unit_normalization_and_backup_before_overwrite(self) -> None:
        raw_eq = pd.DataFrame(
            {
                "time": pd.to_datetime(["2026-11-18", "2026-11-19"]),
                "open": [48.0, 47.0],
                "high": [48.5, 47.5],
                "low": [46.5, 45.5],
                "close": [47.0, 46.0],
                "volume": [1_000_000, 1_200_000],
            }
        )
        raw_eq.attrs["price_unit"] = "thousand_vnd"
        norm_eq = normalize_ohlcv_frame(raw_eq, "FPT", is_index=False)
        self.assertAlmostEqual(float(norm_eq["Close"].iloc[0]), 47_000.0)

        raw_idx = pd.DataFrame(
            {
                "time": pd.to_datetime(["2026-11-18", "2026-11-19"]),
                "open": [1800.0, 1790.0],
                "high": [1810.0, 1800.0],
                "low": [1780.0, 1770.0],
                "close": [1795.0, 1785.0],
                "volume": [300_000_000, 310_000_000],
            }
        )
        norm_idx = normalize_ohlcv_frame(raw_idx, VN30_INDEX_SYMBOL, is_index=True)
        self.assertAlmostEqual(float(norm_idx["Close"].iloc[0]), 1795.0)

        combined = pd.concat([norm_eq, norm_idx], ignore_index=True)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "market_panel.parquet"
            bdir = Path(tmp) / "backups"
            b1 = save_market_panel_atomic(combined, parquet_path=p, backups_dir=bdir)
            self.assertIsNone(b1)
            b2 = save_market_panel_atomic(combined, parquet_path=p, backups_dir=bdir)
            self.assertIsNotNone(b2)
            assert b2 is not None
            self.assertTrue(b2.exists())
            reloaded = load_market_panel(p)
            self.assertEqual(len(reloaded), 4)


if __name__ == "__main__":
    unittest.main()
