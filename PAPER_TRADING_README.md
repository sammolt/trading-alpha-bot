# 🤖 Trading Alpha Paper Trading System

Automated paper trading implementation of the Trading Alpha™ methodology.

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd /Users/molt/.openclaw/workspace/trading-alpha-bot

# Install core dependencies
pip3 install --user pyyaml pandas numpy yfinance aiohttp asyncio

# Or use the requirements file
pip3 install --user -r requirements.txt
pip3 install --user -r requirements-paper.txt
```

### 2. Run Backtest

```bash
python3 paper_trading.py backtest BTCUSDT
python3 paper_trading.py backtest ETHUSDT
python3 paper_trading.py backtest SOLUSDT
```

### 3. Start Live Paper Trading

```bash
python3 paper_trading.py live BTCUSDT ETHUSDT SOLUSDT
```

## 📁 Files

```
trading-alpha-bot/
├── paper_trading.py           # Main paper trading system
├── bot/
│   └── main.py               # Production bot with alerts
├── indicators/
│   ├── alpha_trend.py       # Alpha Trend indicators
│   └── htf_ltf_suite.py     # HTF/LTF indicators
├── requirements.txt          # Production dependencies
└── requirements-paper.txt   # Paper trading dependencies
```

## 🎯 Strategy Implemented

| Indicator | Signal | Weight |
|-----------|--------|--------|
| Alpha Trend Bullish | BUY | +2 |
| Alpha Trend Bearish | SELL | +2 |
| Micro Trend Dot (Green) | BUY | +1 |
| Micro Trend Dot (Red) | SELL | +1 |
| Turquoise Reversal | Strong BUY | +2 |
| Yellow Reversal | Strong SELL | +2 |
| HTF Squeeze Breakout | Very Strong | +3 |
| LTF Squeeze Breakout | Strong | +2 |

## 📊 Configuration

Edit `paper_trading.py` to adjust:

```python
trader = PaperTrader(
    initial_balance=10000,    # Starting capital
    risk_per_trade=0.02,     # 2% risk per trade
    stop_loss_pct=0.05,       # 5% stop loss
    take_profit_pct=0.15      # 15% take profit
)
```

## 📈 Supported Symbols

| Symbol | Type |
|--------|------|
| BTCUSDT | Crypto |
| ETHUSDT | Crypto |
| SOLUSDT | Crypto |
| AAPL | Stock |
| EURUSD | Forex |

## 📋 Sample Output

```
🔍 Running backtest for BTCUSDT...
📊 Loaded 8760 candles from 2024-02-01 to 2025-02-01

🚀 Starting paper trading simulation...
Progress: 100/8760 bars | Balance: $10,000.00
Progress: 200/8760 bars | Balance: $10,234.56
Progress: 300/8760 bars | Balance: $10,567.89
...

📈 BACKTEST RESULTS FOR BTCUSDT
==================================================
💰 Balance: $12,345.67
📈 Total P&L: $2,345.67 (23.46%)
🎯 Win Rate: 65.0% (13W/7L)
📊 Open Positions: 0
📋 Completed Trades: 20

✅ FILLED: BUY 0.15 BTCUSDT @ $50,234.56
🚪 CLOSED: BTCUSDT @ $52,345.67 | P&L: $345.67 (4.2%)

📄 Report exported to backtest_BTCUSDT_20260205_143022.json
```

## 🎮 How It Works

1. **Fetch Data** - Get historical price data from Yahoo Finance
2. **Calculate Indicators** - Alpha Trend + HTF/LTF signals
3. **Score Signals** - Combine multi-timeframe confirmations
4. **Generate Trades** - BUY/SELL based on confidence threshold
5. **Risk Management** - Position sizing, stop loss, take profit
6. **Track Performance** - P&L, win rate, trade history

## 🔧 Customization

### Add New Symbols

```python
symbols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "AAPL", "EURUSD"]
```

### Adjust Confidence Threshold

```python
# Higher = Fewer but more confident trades
trader.min_confidence = 80  # Default: 70
```

### Change Risk Parameters

```python
trader.risk_per_trade = 0.01   # 1% per trade (safer)
trader.stop_loss_pct = 0.03     # 3% stop loss
trader.take_profit_pct = 0.10  # 10% take profit
```

## 📊 Performance Reports

Backtests generate JSON reports:

```json
{
  "timestamp": "2026-02-05T14:30:22",
  "account": {
    "balance": 12345.67,
    "total_pnl": 2345.67,
    "total_pnl_pct": 23.46,
    "win_rate": 65.0,
    "wins": 13,
    "losses": 7
  },
  "trade_history": [...]
}
```

## 🔗 Next Steps

1. **Run Backtests** - Test on multiple symbols
2. **Optimize Parameters** - Adjust for better performance
3. **Connect Live Data** - Use ccxt for real exchange data
4. **Add Alerts** - Configure Telegram/Discord notifications
5. **Paper Trade** - Practice with fake money
6. **Go Live** - Connect to real exchange API

## ⚠️ Disclaimer

Not financial advice. Paper trading involves simulated results - actual trading results may differ. Always use proper risk management.
