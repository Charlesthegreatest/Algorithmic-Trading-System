"""
VHM Parameter Sweep — 30 Backtest Runs
=======================================
Grid:
  max_concurrent  : [1, 2, 3]
  init_atr_mult   : [1.5, 2.0, 2.5, 3.0, 3.5]
  trail_atr_mult  : [2.0, 2.5]
  → 3 × 5 × 2 = 30 unique combinations

Fixed params:
  vol_mult   = 1.2
  vol_win    = 20
  atr_period = 14
  Data       = VHM  |  2022-01-01 → 2024-12-31  (3 years)
"""

import sys
import warnings
import itertools
import textwrap
from datetime import date

import numpy as np
import pandas as pd

sys.path.append(r"c:\Users\Nikita Khroutchiev\Documents\Trading")
warnings.filterwarnings("ignore")

from strategy import fetch_historical_data, calculate_indicators, generate_signals_and_backtest

# ── CONFIG ────────────────────────────────────────────────────────────────────
SYMBOL     = "VHM"
START_DATE = "2024-01-01"
END_DATE   = "2026-08-19"
FIXED = {"vol_mult": 1.2, "vol_win": 20, "atr_period": 14}

GRID = {
    "max_concurrent": [1, 2, 3],
    "init_atr_mult":  [1.5, 2.0, 2.5, 3.0, 3.5],
    "trail_atr_mult": [2.0, 2.5],
}
# 3 × 5 × 2 = 30 runs
COMBOS = list(itertools.product(
    GRID["max_concurrent"],
    GRID["init_atr_mult"],
    GRID["trail_atr_mult"],
))
assert len(COMBOS) == 30, f"Expected 30 combos, got {len(COMBOS)}"

OUTPUT_CSV = r"c:\Users\Nikita Khroutchiev\Documents\Trading\vhm_sweep_2024_2026_results.csv"
OUTPUT_MD  = r"c:\Users\Nikita Khroutchiev\Documents\Trading\vhm_sweep_2024_2026_report.md"

# ── FETCH DATA ONCE ───────────────────────────────────────────────────────────
print(f"Fetching {SYMBOL} from {START_DATE} to {END_DATE}...")
df_raw, is_real, err = fetch_historical_data(SYMBOL, START_DATE, END_DATE)
if df_raw.empty:
    print("ERROR: could not fetch data. Aborting.")
    sys.exit(1)
print(f"  → {len(df_raw)} daily bars loaded (real data: {is_real})")

# ── HELPER: compute stats for one set of closed trades ────────────────────────
def compute_stats(df_trades: pd.DataFrame) -> dict:
    closed = df_trades[df_trades["Action"] == "FULL_CLOSE"].copy()
    total  = len(closed)
    if total == 0:
        return {
            "total_trades": 0, "win_rate": 0, "total_return": 0,
            "max_dd": 0, "avg_rr": 0,
            "avg_win": 0, "avg_loss": 0,
            "best_trade": 0, "worst_trade": 0,
            "avg_bars_held": 0,
        }

    wins  = closed[closed["PnL %"] > 0]["PnL %"]
    loss  = closed[closed["PnL %"] <= 0]["PnL %"]

    win_rate = len(wins) / total
    avg_win  = wins.mean() if len(wins) > 0 else 0.0
    avg_loss = loss.mean() if len(loss) > 0 else 0.0
    avg_rr   = abs(avg_win / avg_loss) if avg_loss != 0 else np.nan

    # compound equity curve
    capital  = 1_000_000.0
    curve    = [capital]
    for pnl in closed["PnL %"]:
        capital *= (1 + pnl)
        curve.append(capital)
    total_return = (curve[-1] / 1_000_000) - 1

    eq  = pd.Series(curve)
    dd  = ((eq - eq.cummax()) / eq.cummax()).min()

    return {
        "total_trades":  total,
        "win_rate":      win_rate,
        "total_return":  total_return,
        "max_dd":        dd,
        "avg_rr":        avg_rr,
        "avg_win":       avg_win,
        "avg_loss":      avg_loss,
        "best_trade":    closed["PnL %"].max(),
        "worst_trade":   closed["PnL %"].min(),
        "avg_bars_held": closed["Bars Held"].mean() if "Bars Held" in closed.columns else 0,
    }

# ── RUN SWEEP ─────────────────────────────────────────────────────────────────
results = []
base_params = dict(FIXED)
for run_no, (mc, init_m, trail_m) in enumerate(COMBOS, start=1):
    params = {**base_params, "max_concurrent": mc,
              "init_atr_mult": init_m, "trail_atr_mult": trail_m}

    df_calc            = calculate_indicators(df_raw, params)
    df_res, df_trades  = generate_signals_and_backtest(df_calc, params)
    stats              = compute_stats(df_trades)

    row = {
        "Run":            run_no,
        "Max_Concurrent": mc,
        "Init_ATR_Mult":  init_m,
        "Trail_ATR_Mult": trail_m,
        **stats,
    }
    results.append(row)
    status = (
        f"  Run {run_no:02d}/30 | "
        f"mc={mc}  init={init_m:.1f}  trail={trail_m:.1f} | "
        f"Trades={stats['total_trades']:>2}  "
        f"Return={stats['total_return']:>+7.1%}  "
        f"WR={stats['win_rate']:>5.1%}  "
        f"RR={stats['avg_rr']:.2f}"
    )
    print(status)

# ── BUILD DATAFRAME & SORT ────────────────────────────────────────────────────
df_res = pd.DataFrame(results)
df_sorted = df_res.sort_values("total_return", ascending=False).reset_index(drop=True)

# Save CSV
df_sorted.to_csv(OUTPUT_CSV, index=False)
print(f"\nCSV saved → {OUTPUT_CSV}")

# ── MARKDOWN REPORT ───────────────────────────────────────────────────────────
def pct(v):  return f"{v:+.2%}"
def f2(v):   return f"{v:.2f}"
def f1(v):   return f"{v:.1f}"

md_lines = []
md_lines += [
    "# VHM Parameter Sweep Report",
    "",
    f"**Symbol:** {SYMBOL}  |  **Period:** {START_DATE} → {END_DATE}  |  **Total Runs:** 30",
    "",
    "**Fixed Parameters:**",
    f"- Volume Multiplier : {FIXED['vol_mult']}×",
    f"- Vol MA Window     : {FIXED['vol_win']}",
    f"- ATR Period        : {FIXED['atr_period']}",
    "",
    "**Swept Parameters:**",
    f"- Max Concurrent Trades : {GRID['max_concurrent']}",
    f"- Initial ATR Multiplier: {GRID['init_atr_mult']}",
    f"- Trailing ATR Multiplier: {GRID['trail_atr_mult']}",
    "",
    "---",
    "",
    "## 🏆 Top 5 Runs by Total Return",
    "",
    "| Rank | mc | Init ATR | Trail ATR | Trades | Win Rate | Total Return | Max DD | Avg R:R | Best Trade | Worst Trade |",
    "|------|-----|----------|-----------|--------|----------|-------------|--------|---------|------------|-------------|",
]
for rank, row in df_sorted.head(5).iterrows():
    md_lines.append(
        f"| {rank+1} | {int(row.Max_Concurrent)} | {row.Init_ATR_Mult:.1f}× | {row.Trail_ATR_Mult:.1f}× "
        f"| {int(row.total_trades)} | {row.win_rate:.1%} | **{pct(row.total_return)}** "
        f"| {pct(row.max_dd)} | {f2(row.avg_rr) if not np.isnan(row.avg_rr) else 'N/A'} "
        f"| {pct(row.best_trade)} | {pct(row.worst_trade)} |"
    )

md_lines += [
    "",
    "---",
    "",
    "## 📉 Bottom 5 Runs by Total Return",
    "",
    "| Rank | mc | Init ATR | Trail ATR | Trades | Win Rate | Total Return | Max DD | Avg R:R |",
    "|------|-----|----------|-----------|--------|----------|-------------|--------|---------|",
]
for rank, row in df_sorted.tail(5).iterrows():
    md_lines.append(
        f"| {rank+1} | {int(row.Max_Concurrent)} | {row.Init_ATR_Mult:.1f}× | {row.Trail_ATR_Mult:.1f}× "
        f"| {int(row.total_trades)} | {row.win_rate:.1%} | {pct(row.total_return)} "
        f"| {pct(row.max_dd)} | {f2(row.avg_rr) if not np.isnan(row.avg_rr) else 'N/A'} |"
    )

# Summary stats across all runs
md_lines += [
    "",
    "---",
    "",
    "## 📊 Sweep Summary Statistics",
    "",
    f"| Metric | Value |",
    f"|--------|-------|",
    f"| Best Total Return  | **{pct(df_sorted.total_return.max())}** (Run {int(df_sorted.iloc[0].Run)}) |",
    f"| Worst Total Return | {pct(df_sorted.total_return.min())} (Run {int(df_sorted.iloc[-1].Run)}) |",
    f"| Avg Total Return   | {pct(df_sorted.total_return.mean())} |",
    f"| Median Win Rate    | {df_sorted.win_rate.median():.1%} |",
    f"| Best Avg R:R       | {df_sorted.avg_rr.max():.2f} |",
    f"| Lowest Max DD      | {pct(df_sorted.max_dd.max())} |",
    f"| Deepest Max DD     | {pct(df_sorted.max_dd.min())} |",
    f"| Best Single Trade  | {pct(df_sorted.best_trade.max())} |",
    "",
    "---",
    "",
    "## 📋 Full Results Table (sorted by Total Return)",
    "",
    "| Run | mc | Init ATR | Trail ATR | Trades | Win Rate | Total Return | Max DD | Avg R:R | Avg Win | Avg Loss | Best | Worst | Avg Bars |",
    "|-----|-----|----------|-----------|--------|----------|-------------|--------|---------|---------|----------|------|-------|----------|",
]
for _, row in df_sorted.iterrows():
    rr = f2(row.avg_rr) if not np.isnan(row.avg_rr) else "N/A"
    md_lines.append(
        f"| {int(row.Run)} | {int(row.Max_Concurrent)} | {row.Init_ATR_Mult:.1f}× | {row.Trail_ATR_Mult:.1f}× "
        f"| {int(row.total_trades)} | {row.win_rate:.1%} | {pct(row.total_return)} "
        f"| {pct(row.max_dd)} | {rr} "
        f"| {pct(row.avg_win)} | {pct(row.avg_loss)} "
        f"| {pct(row.best_trade)} | {pct(row.worst_trade)} | {row.avg_bars_held:.1f} |"
    )

md_lines += [
    "",
    "---",
    "",
    "## 💡 Observations",
    "",
    "- The table above is sorted **best → worst** by Total Return.",
    "- `mc` = Max Concurrent Trades.",
    "- All exits are evaluated on the **closing price** of the triggering bar (no intraday whip).",
    "- The Trailing Stop ratchets **upward only** — it never retreats even when ATR expands.",
    "- Results reflect the 3-year VHM dataset. Past performance does not guarantee future results.",
]

md_content = "\n".join(md_lines)
with open(OUTPUT_MD, "w", encoding="utf-8") as f:
    f.write(md_content)
print(f"Report saved → {OUTPUT_MD}")
