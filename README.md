# Algorithmic Trading System

A quantitative trend-following and breakout backtesting engine with an End-of-Day (EOD) signal radar for **HOSE-listed Vietnamese equities** (`Top 100 HOSE`: `VN30` + `Midcap` constituents). Built in Python with vectorized matrix factor computation, an event-driven portfolio simulator modeling Vietnamese exchange microstructure, and a fast chartless Streamlit terminal.

> **Live Demo:** [https://algorithmic-trading-system-lmykeqqdzqtzfkcbctinnp.streamlit.app/](https://algorithmic-trading-system-lmykeqqdzqtzfkcbctinnp.streamlit.app/)
>
> *Note: Hosted on Streamlit Community Cloud — the app may take a few seconds to wake up after being idle.*

---

## System Architecture & Data Pipeline

The codebase separates configuration, data ingestion, pure vectorized indicator computation, event-driven portfolio simulation, and UI presentation into five modules:

```mermaid
flowchart LR
    API["vnstock Gen 6 API<br/>(dnse primary · ssi/tcbs/fhsc fallback)"] -->|"Manual EOD Sync (0.5s pacing + backoff)"| DM["data_manager.py<br/>Schema Validation · VND Normalization · Atomic Save"]
    DM -->|"Timestamped backup to backups/"| PQ["data/market_panel.parquet<br/>(Date, Ticker, OHLCV · 100 Equities + VN30 Index)"]
    CFG["config.py<br/>Parameters & Universe"] --> DM
    CFG --> FAC["factors.py<br/>Vectorized 2D Matrix Engine"]
    PQ -->|"Loaded directly on startup"| FAC
    FAC -->|"Aligned Factor Matrices"| ENG["engine.py<br/>Portfolio Simulator & HOSE Microstructure"]
    CFG --> ENG
    ENG -->|"KPIs · Equity Curve · EOD Radar · Audit"| APP["app.py<br/>Streamlit Quant Terminal"]
```

### Universe Construction (`Top 100 HOSE`)
- **Dataset (`data/universe_100.json` & `data/market_panel.parquet`):** Covers **100 liquid HOSE-listed common stocks** (`30 VN30` constituents and `70 Midcap` stocks) alongside the `VN30` index benchmark (`136,023` daily bars spanning `2021-01-04` to `2026-12-08`).
- **Instrument Filtering:** Common equities are 3-character HOSE stock symbols (`type == "stock"`), excluding covered warrants (8-character codes such as `CFPT2601`), ETFs (`E1VFVN30`, `FUE*`), and bonds.

### Data Sync & Integrity (`data_manager.py`)
- **Instant Local Startup:** On startup, `app.py` reads the pre-built `data/market_panel.parquet` and `data/panel_meta.json` directly from disk and **never** triggers an automatic API backfill on page load.
- **Incremental EOD Updates & Pacing:** Clicking `Update VN30 Data (EOD)` in the sidebar queries `vnstock` Generation 6 (`dnse` primary, with keyed fallback across `ssi`, `tcbs`, `fhsc`) using `0.5s` per-symbol pacing and up to 3 exponential-backoff retries. Existing symbols fetch a 5-day overlap window from their latest stored date to bridge weekends/holidays; new symbols fetch 5 years of daily OHLCV history.
- **Unit Normalization & Safe Writes:** Equity OHLC prices returned in `thousand_vnd` are normalized (`× 1,000`) to full VND while the `VN30` benchmark index remains in raw index points. Before overwriting `market_panel.parquet`, the manager deduplicates on `['Date', 'Ticker']`, validates positive finite OHLC and non-negative volume, writes a timestamped snapshot to `backups/`, and performs an atomic temp-file replacement (`os.replace`).

---

## Active Strategy Mechanics

All rolling windows, moving averages, and cross-sectional rankings at bar $t$ are strictly causal ($\le t$), computed across aligned `(Date × Ticker)` 2D NumPy/Pandas matrices in `factors.py` with zero negative shifts or centered windows.

### 1. Pre-Entry Filters
1. **Regime Filter (`KAMA / ER / CHOP / ADX`):** A ticker passes the trend-regime filter at bar $t$ iff all four conditions hold:
   - **Kaufman Adaptive Moving Average (`KAMA`, `fast=2`, `slow=30`):** $Close_t > KAMA_t$ and $KAMA_t > KAMA_{t-1}$.
   - **Efficiency Ratio (`ER_10`):** $ER_{10,t} = \frac{|Close_t - Close_{t-10}|}{\sum_{k=0}^{9} |Close_{t-k} - Close_{t-k-1}|} \ge 0.30$.
   - **Choppiness Index (`CHOP_14`):** $CHOP_{14,t} = 100 \times \frac{\log_{10}\left(\sum_{k=0}^{13} TR_{t-k} / (\max_{0 \le k \le 13} High_{t-k} - \min_{0 \le k \le 13} Low_{t-k})\right)}{\log_{10}(14)} < 52.0$.
   - **Average Directional Index (`ADX_14`):** Wilder-smoothed $ADX_{14,t} > 20.0$.
2. **Liquidity Floor (`ADTV_20`):** Independently enforced on all `Lot 1` entries regardless of ranking toggles:
   - 20-day rolling average daily trading value $\text{mean}_{20}(Close \times Volume) \ge 30{,}000{,}000{,}000\text{ VND}$ (**30B VND/day**).

### 2. Entry Signal & Cross-Sectional Tie-Breaker
- **Breakout Entry Trigger:** On bar $t$, a liquid, regime-passing stock generates a buy signal iff all four momentum rules hold:
  1. **20-Bar High Breakout:** $Close_t > \max_{1 \le k \le 20}(High_{t-k})$.
  2. **Candle Conviction:** $\frac{Close_t - Open_t}{High_t - Low_t} \ge 0.65$ (evaluated safely as `0.0` when $High_t = Low_t$).
  3. **Volume Surge:** $Volume_t \ge 1.8 \times SMA_{20}(Volume)_{t-1}$.
  4. **Volatility Expansion:** $ATR_{14,t} > 1.2 \times SMA_{50}(ATR_{14})_t$.
- **Cross-Sectional Tie-Breaker:** When multiple stocks trigger on the same bar and open portfolio slots are limited, candidates are ranked in descending order of ATR-normalized **Relative Strength (`RS_Score`)**:
  $$RS\_Score_{i,t} = 0.5 \times \left(\frac{Close_{i,t} - Close_{i,t-20}}{ATR_{14,i,t}}\right) + 0.5 \times \left(\frac{Close_{i,t} - Close_{i,t-40}}{ATR_{14,i,t}}\right)$$

### 3. Position Sizing & Risk Control
- **Defaults:** Initial Capital `1,000,000,000 VND`, Max Position (`Lot 1`) `20%` of NAV, Risk per Trade `1.5%` of NAV, Max Concurrent Positions `5`.
- **Base `Lot 1` Allocation:**
  $$\text{Target VND} = \min\left(\text{Max\_Pos\_Pct} \times \text{NAV},\; \frac{\text{Risk\_Per\_Trade\_Pct} \times \text{NAV}}{(M_1 \times ATR_{14,t}) / Price_t}\right)$$
  bounded by available cash (`cash / (1 + buy_fee_pct)`), divided by the slippage-adjusted entry price, and rounded down to the nearest HOSE 100-share board lot.

### 4. Exit & Scaling Mechanics
- **One-Way Monotonic Ratchet Stop-Loss:** On `Lot 1` entry, the initial stop is set at $SL_0 = Entry\_Price - M_1 \times ATR_{14,entry}$ ($M_1 = 2.6$). On every subsequent bar $t$, the trailing candidate is $SL_{calc,t} = Highest\_High_{0..t} - M_t \times ATR_{14,t}$, updated via:
  $$SL_{active,t} = \max(SL_{active,t-1},\; SL_{calc,t})$$
  The active stop never moves downward—even if $ATR_{14}$ expands sharply—and exits trigger strictly on daily Close ($Close_t < SL_{active,t}$).
- **`Asymmetric Pyramiding (50/25%)`:** Up to two scale-in lots (**Lot 2** at `50%` and **Lot 3** at `25%` of `Lot 1` shares, rounded down to 100-share lots) may be added when no forced exit is pending and all three checks pass:
  1. **Causal Continuation:** $Close_t > \text{Prior\_Lot\_Highest\_High}_{t-1} + 0.5 \times ATR_{14,t}$ (prior-lot high measured strictly through bar $t-1$).
  2. **Volume Confirmation:** $Volume_t \ge 1.2 \times SMA_{20}(Volume)_{t-1}$.
  3. **Stop-Above-Cost Guard:** $SL_{active,t} > \text{new Weighted Average Cost}$ (recalculated across all lots including the new scale-in) with sufficient cash available. Once `>= 2` lots are held, the trailing ATR multiplier tightens from `2.6` to `2.2`.

---

## Vietnam Market Microstructure Modeling (`engine.py`)

- **100-Share Board Lots:** All `Lot 1` and pyramid share counts round down to integer multiples of `100` shares.
- **`T+2.5` Settlement Lock:** Each lot tracks its own `entry_bar_idx` independently and cannot be sold until bar $T + 2$ (`settlement_days = 2`). If a stop-loss triggers while a lot is still unsettled, that lot is flagged for forced exit and automatically liquidated on the exact clearing bar (`[T+2.5 Forced]`).
- **`±7%` Daily Price Limits & Zero-Volume Guards:** Buys are blocked on zero-volume/halted bars or locked ceilings (`High == Low` with daily return $\ge +6.5\%$). Sells are deferred on zero-volume bars or locked floors (`High == Low` with daily return $\le -6.5\%$) until the next tradable bar.
- **Explicit Costs & Slippage:** Deducts `0.15%` brokerage fee on buys, `0.25%` on sells (`0.15%` brokerage + `0.10%` securities transaction tax), and `0.20%` execution slippage per side.
- **Execution Modes:**
  - **`ATC_CLOSE` (Default):** Signals and stops evaluated on bar $t$ Close execute at `Close_t` (modeling HOSE's closing ATC session).
  - **`NEXT_OPEN`:** Signals and stops detected at `Close_{t-1}` queue and execute at `Open_t`, providing a strict next-bar execution-delay stress test.

---

## Dashboard Overview & Local Setup

### Streamlit Terminal (`app.py`)
- **Sidebar Controls:** Manual EOD data updater, `Capital, Risk & Execution` parameters (capital, max position %, risk per trade %, max concurrent positions, slippage %, execution mode, optional date range), `Strategy Modules` (`Regime Filter (KAMA / ER / CHOP / ADX)` and `Asymmetric Pyramiding (50/25%)`), and `Core Thresholds & Multipliers`.
- **Workspace Tabs:**
  1. **`📊 Executive Performance`:** 8 KPI metric cards (`Net Profit %`, `CAGR`, `Profit Factor`, `Win Rate %`, `Expectancy (R)`, `Max Drawdown %`, `Sharpe Ratio`, `Total Closed Trades`), `Portfolio Equity Curve vs. VN30`, and `Underwater Drawdown %`.
  2. **`📡 EOD Top 100 Radar`:** Cross-sectional EOD funnel metrics and sortable radar table (`Close`, `20D Liq (B VND)`, `RS_Score`, `ER(10)`, `CHOP(14)`, `Status`, `Initial SL`, `Suggested Shares`).
  3. **`🗂️ Top 100` (`Top 100 cổ phiếu — Audit & Active Ledger`):** Open multi-lot ledger (`T+2.5` tradable vs. locked shares, WAC, active SL) plus a searchable, sortable ticker audit accordion with per-lot trade histories and direct `TradingView` (`HOSE:{TICKER}`) links.

### Run Locally
```bash
git clone https://github.com/Charlesthegreatest/Algorithmic-Trading-System.git
cd Algorithmic-Trading-System
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

### Validation Notes & Limitations
- **Cash Drag:** Strict trend-regime and breakout filters produce selective trade frequency, leaving capital idle in cash during prolonged sideways or bear markets.
- **Static Constituent List Bias:** Backtesting across current `Top 100` (`VN30` + `Midcap`) constituents over 2021–2026 introduces survivorship bias relative to point-in-time historical index/liquidity membership.
- **`ATC_CLOSE` vs. `NEXT_OPEN`:** Same-bar `ATC_CLOSE` modeling assumes orders can be sized and filled at the ATC closing auction; use `NEXT_OPEN` in the sidebar to verify robustness under overnight gap/open-fill delay.
- **Locked-Floor Gap Risk under `T+2.5`:** Midcap stocks experiencing consecutive `-7%` limit-down sessions during the 2-day settlement window cannot be liquidated until settlement clears and liquidity returns, amplifying tail losses beyond the theoretical stop price.

---

## Disclaimer
*This project is built strictly for quantitative research, educational study, and paper-trading simulation only — it does not constitute financial or investment advice, and makes no live brokerage order executions.*
