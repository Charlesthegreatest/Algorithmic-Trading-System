---
name: quant-audit
description: >-
  Mandatory quantitative audit checklist for creating, modifying, or reviewing
  technical indicators, trading strategies, feature pipelines, or backtesting
  engines. Activates whenever working on OHLCV calculations, signal generation,
  execution simulation, or performance evaluation.
---

# Quant Audit Checklist

Run this audit before finalizing any change to indicators, trading strategies,
feature engineering, or backtesting engines. Every item is mandatory; fail the
audit and fix violations before reporting completion.

## 1. Zero Look-Ahead Bias

- **Next-Bar Execution Only**: Never use bar `t` data (Close, High, Low, Volume,
  or derived indicators) to execute orders at bar `t` Open, High, or Low.
  Signals computed at the close of bar `t` may execute at bar `t+1` Open at the
  earliest.
- **No Negative Shifts**: Strictly forbid `shift(-n)` (for any `n > 0`) in
  indicator calculations, signal alignment, or feature engineering.
- **Trailing Normalization Only**: All scaling and normalization (Z-score,
  MinMax, rank/percentiles) must use trailing `rolling()` (or strictly causal
  expanding) windows—never full-sample `.mean()`, `.std()`, `.min()`, or
  `.max()` across future bars.

## 2. Realistic Execution & Market Microstructure

- **Explicit Transaction Costs**: Every backtest must explicitly deduct
  round-trip brokerage fees (buy + sell), applicable sell taxes, and modeled
  slippage from trade PnL and equity curves.
- **Liquidity & Price-Limit Guards**:
  - Reject or defer fills on zero-volume / halted bars.
  - Enforce price-limit constraints: forbid buying when price is locked at
    ceiling (`limit-up`) or selling when locked at floor (`limit-down`) with
    dried-up liquidity.
  - Respect market settlement cycle constraints (e.g., T+N cash/share
    availability before re-selling or re-deploying proceeds).

## 3. Time-Series Integrity & Vectorization

- **Chronological & Unique Index**: Always enforce `df = df.sort_index()` and
  assert no duplicate timestamps (`assert not df.index.has_duplicates`) before
  computing any indicator or backtest step.
- **Vectorization Required**: Forbid row-by-row iteration (`df.iterrows()`,
  `df.itertuples()`, or row-wise `df.apply(..., axis=1)`) over historical
  OHLCV series. Use vectorized Pandas, NumPy, or compiled array operations.

## Audit Verification Steps

1. Inspect signal-to-fill alignment (`signal.shift(1)` vs `open` at `t+1`) and
   grep modified files for `shift(-`, `iterrows`, and `apply(`.
2. Confirm transaction costs, slippage, volume/limit-price filters, and
   settlement rules are applied in the backtest path.
3. Run `pytest` on synthetic OHLCV edge-case fixtures (missing bars, gaps,
   zero-volume, limit-up/limit-down days) and verify all checks pass.
