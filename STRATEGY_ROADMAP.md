# 🧠 Strategy Roadmap

> **Purpose:** A focused, living document for planning the next improvements to the engine. Keep ideas concise and actionable.
> 
> **Status labels:** ✅ Done | 🔨 Next | 🔬 To Evaluate | 💡 Raw Idea

---

## ✅ Current System (v3.0 — Live)

| Component | Rule |
|---|---|
| **Buy** | `Close > HMA20 > HMA50` + `RSI < 60` + `Volume > 1.4× Vol_MA20` |
| **Sell — Path A** | (`Close < HMA20` OR `HMA20 < HMA50`) + Volume confirmed + Red candle |
| **Sell — Path B** | `RSI >= 70` (overbought) + Red candle |
| **Sell — Path C** | Bearish RSI Divergence + Red candle |
| **TP1** | Sell 30% at +8% gain → SL moves to break-even |
| **Hard SL** | Fixed % below entry (default 5%) |

---

## 🔨 Phase 3 — Next Priorities

### 3.1 ATR-Based Dynamic Stop-Loss
Replace the fixed % SL with an ATR multiple so the stop breathes with market volatility.
- **Rule:** `SL = Entry - (ATR_14 × multiplier)` (default multiplier = 2.0)
- **Why:** A 5% SL is too wide in calm markets and too tight in volatile ones. ATR adapts automatically.
- **New slider:** `ATR Multiplier` (range 1.0–4.0, default 2.0)

### 3.2 Trailing Stop After TP1
After TP1 fires, instead of freezing the SL at break-even, trail it using ATR.
- **Rule:** `SL = bar_high - (ATR_14 × 1.5)`, updated each bar while position is open.
- **Why:** The runner currently dies at break-even. A trailing stop locks in more profit as the trade matures.

### 3.3 Max Holding Days (Time-Based Stop)
If a position is open for more than N days with no TP or SL hit, close it.
- **Rule:** `bars_held > max_hold_days → force close at market`
- **Why:** Dead capital in a stalling position blocks new entries.
- **New slider:** `Max Holding Days` (range 5–60, default 15)

---

## 🔬 Ideas to Evaluate Later

### VNINDEX Regime Filter
Only open new positions when VNINDEX is also in `Regime_Up` (HMA20 > HMA50 on the index).
- Blocks individual stock buys during broad market downturns.
- Requires fetching VNINDEX as a second data series.

### TP2 / R-Multiple Targets
Add a second take-profit at `Entry + 2R` (where R = Entry − SL distance).
- Sells another 30% at TP2, leaves 40% runner for full exit signal.
- Makes profit targets proportional to the actual risk of each trade.

### Slippage & Commission Model
Add ~0.15% round-trip transaction cost to every trade in the backtest.
- VN market fees: ~0.1% buy + 0.1% sell tax.
- Currently the backtester ignores this — live returns will be lower.

---

## 📌 Notes

> Add observations here after each backtest session.

- `[DATE]` —
