# Quantitative Trading Dashboard: Introduction & Usage Guide

Welcome to the Quantitative Trading Dashboard! This document explains how the trading system works, what metrics it provides, and how to interpret its signals.

## Overview
This system is a **MACD + RSI Strategy Backtester** built for the Vietnamese stock market using `vnstock` and Streamlit. It is designed to test how a specific set of technical rules would have performed historically on a given stock.

## How the System Works

### 1. "Buying or Not" (Signal Generation)
The system uses a combination of two popular technical indicators to decide whether to generate a buy or sell signal:
*   **MACD (Moving Average Convergence Divergence):** Used to identify trend direction and momentum.
*   **RSI (Relative Strength Index):** Used to identify overbought or oversold conditions.

### 2. Entry and Exit Points
The system operates on a "Long-only" basis, meaning it only looks for opportunities to buy low and sell high (no short selling). It holds a maximum of one position at a time.

*   **Entry Point (BUY Signal):** A buy signal is triggered when the MACD line crosses **above** its signal line (indicating bullish momentum) **AND** the RSI is **below** the configured overbought threshold (ensuring the stock isn't already too extended). The entry price is the closing price of the candle where this signal occurs.
*   **Exit Point (SELL Signal):** A sell signal is triggered when the MACD line crosses **below** its signal line (indicating bearish momentum) **AND** the RSI is **above** the configured oversold threshold. The exit price is the closing price of the candle where this signal occurs.

### 3. Performance Metrics (Including Win Rate)
When you run a backtest for a specific stock over a chosen time period, the dashboard calculates several Key Performance Indicators (KPIs) in the top area:
*   **Win Rate:** The percentage of closed trades that resulted in a profit.
*   **Risk:Reward (R:R):** The average return of a winning trade divided by the average return of a losing trade.
*   **Total Return:** The cumulative profit/loss over the entire backtest period.
*   **Max Drawdown:** The largest peak-to-trough drop in your portfolio value, indicating the maximum historical risk.
*   **Open Position:** Indicates if the system is currently holding a stock at the end of the selected date range.

---

## ⚠️ Missing Features & Limitations

Based on your inquiry, here are a few things this system currently **does not** do or lacks:

1.  **Stock Rating / Scoring:** The system **does not** rate a stock (e.g., giving it a score of 85/100 or a "Strong Buy" fundamental rating). It only provides binary "Buy" or "Sell" signals based strictly on the MACD and RSI mathematical rules. If you want a system that scans and ranks multiple stocks based on strength, we would need to build a new scanner module.
2.  **Live Trading Execution:** This is an analytical backtesting and visualization dashboard. It tells you what *would* have happened historically and what the current signals are, but it **does not** connect to a broker to automatically place real trades for you.
3.  **Portfolio Management:** The system tests one stock at a time (selected in the sidebar). It does not manage a diversified portfolio or suggest position sizing across multiple assets.
4.  **Short Selling:** The strategy only goes "long" (buying to profit from price increases). It does not test short selling.

## 🚀 How to Open & Run the System

Follow these step-by-step instructions to set up the environment and launch the interactive Streamlit dashboard.

### 1. Prerequisites
- **Python 3.10+** must be installed on your system.

### 2. Open Terminal & Navigate to Project
Open your Terminal, PowerShell, or Command Prompt and navigate to the project directory:
```bash
cd "c:\Users\Nikita Khroutchiev\Documents\Trading"
```

### 3. Set Up & Activate Virtual Environment (Recommended)
- **Windows (PowerShell):**
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  ```
  *(If execution policies block script running, execute `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first)*

- **macOS / Linux:**
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  ```

### 4. Install Dependencies
Upgrade `pip` and install all required packages:
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 5. Launch the Dashboard
Run either of the available Streamlit dashboards using your Python environment:

* **Quantitative Trading Dashboard v2.0 (Full Featured):**
  ```bash
  streamlit run trading_system.py
  ```

* **Modular Dashboard (v4):**
  ```bash
  streamlit run app.py
  ```

### 6. Access in Browser
Once executed, Streamlit will start a local web server and automatically open the application in your browser at:
`http://localhost:8501`

If it does not open automatically, copy and paste the `Network URL` or `Local URL` printed in your terminal window into your web browser. You can now adjust strategy parameters, select stock tickers, and view backtest metrics interactively!
