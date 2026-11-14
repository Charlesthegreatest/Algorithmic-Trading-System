---
trigger: glob
globs: "*.py"
description: Architectural separation, type/schema safety, data protection, and verification rules for Python algorithmic trading modules.
---

# Quant Python Engineering Rules

Apply these rules whenever creating, editing, or refactoring `.py` files in
this workspace.

## 1. Strict Architectural Separation

Keep the four system layers strictly decoupled in separate modules/functions:
- **Data Ingestion & Caching**: External market API clients (with rate-limit
  retry and exponential backoff) and local Parquet/SQLite/DB storage adapters.
- **Strategy & Indicator Logic**: Pure functions taking validated OHLCV
  DataFrames and returning signals/Series with no network calls, disk I/O, or
  UI dependencies.
- **Backtest Engine**: Portfolio simulation, transaction costs, slippage,
  liquidity/price-limit guards, settlement cycle tracking, and metrics.
- **Web / API / UI Endpoints**: Presentation and HTTP/Streamlit handlers that
  orchestrate the lower layers without embedding strategy math or raw I/O.

## 2. Code Quality & Data Safety

- **Type Hints**: Require Python type annotations on all function and method
  signatures (parameters and return types).
- **Schema & Null Validation**: Explicitly validate incoming OHLCV DataFrames
  (required columns, monotonic unique datetime index, non-negative volume,
  null/NaN handling) at module boundaries before computation.
- **Memory-Aware Dtypes**: Use compact numeric dtypes (`float32`/`float64`,
  `int32`/`int64`, `category` for repeated ticker symbols) and avoid unnecessary
  DataFrame copies.
- **Strict Local Data-Safety Rule**: NEVER delete, truncate, or overwrite
  existing local market data files (`.csv`, `.parquet`, `.db`, `.sqlite`)
  without first creating a timestamped copy in `backups/` and confirming with
  the user.

## 3. Verification & Git Checkpoints

- **Synthetic Edge-Case Tests**: Every new strategy or indicator requires
  `pytest` unit tests using synthetic OHLCV fixtures covering missing bars,
  overnight price gaps, zero-volume bars, and limit-up/limit-down days.
- **Git Checkpoint Before Refactors**: Before performing any multi-file
  refactor, verify a clean working tree or create a `git commit` safety
  checkpoint first.
