"""
Paper Trading System
Paper trade the Trading Alpha strategy with fake money
"""

import yaml
import json
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from pathlib import Path
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
from enum import Enum
import time

from indicators.alpha_trend import AlphaTrendIndicator, SignalType, TrendState
from indicators.htf_ltf_suite import HTFLTFIndicator

class OrderType(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"

class OrderStatus(Enum):
    OPEN = "OPEN"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    CLOSED = "CLOSED"

@dataclass
class Order:
    id: str
    symbol: str
    order_type: OrderType
    quantity: float
    entry_price: float
    exit_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    status: OrderStatus = OrderStatus.OPEN
    timestamp: datetime = field(default_factory=datetime.now)
    close_timestamp: Optional[datetime] = None
    pnl: float = 0.0
    pnl_pct: float = 0.0
    reason: str = ""

@dataclass
class Position:
    symbol: str
    quantity: float
    entry_price: float
    current_price: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    entry_timestamp: datetime

@dataclass
class PaperAccount:
    balance: float
    starting_balance: float
    orders: List[Order]
    positions: Dict[str, Position]
    trade_history: List[Order]
    total_pnl: float
    total_pnl_pct: float
    win_count: int
    loss_count: int
    win_rate: float

class PaperTrader:
    """
    Paper Trading System for Trading Alpha
    
    Features:
    - Simulate trades based on Alpha signals
    - Realistic fills (market orders at current price)
    - Stop loss / take profit execution
    - Position sizing
    - Performance tracking
    - Export reports
    """
    
    def __init__(self, 
                 initial_balance: float = 10000,
                 risk_per_trade: float = 0.02,  # 2% risk
                 stop_loss_pct: float = 0.05,   # 5% stop
                 take_profit_pct: float = 0.15):  # 15% profit target
        
        self.balance = initial_balance
        self.starting_balance = initial_balance
        self.risk_per_trade = risk_per_trade
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        
        self.orders: List[Order] = []
        self.positions: Dict[str, Position] = {}
        self.trade_history: List[Order] = []
        self.total_pnl = 0.0
        self.total_pnl_pct = 0.0
        self.win_count = 0
        self.loss_count = 0
        
        # Initialize indicators
        self.alpha_trend = AlphaTrendIndicator()
        self.htf_suite = HTFLTFIndicator(htf_mode=True)
        self.ltf_suite = HTFLTFIndicator(htf_mode=False)
        
        # Settings
        self.min_confidence = 70
        self.slippage = 0.001  # 0.1% slippage
    
    def calculate_position_size(self, symbol: str, entry_price: float, 
                               stop_loss: float) -> float:
        """Calculate position size based on risk management"""
        risk_amount = self.balance * self.risk_per_trade
        risk_per_unit = abs(entry_price - stop_loss)
        
        if risk_per_unit == 0:
            return 0
        
        position_size = risk_amount / risk_per_unit
        
        # Max position size (50% of balance)
        max_size = (self.balance * 0.5) / entry_price
        
        return min(position_size, max_size)
    
    def generate_order_id(self) -> str:
        """Generate unique order ID"""
        return f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{np.random.randint(1000, 9999)}"
    
    def place_order(self, symbol: str, order_type: OrderType, 
                    quantity: float, current_price: float,
                    confidence: float, reason: str = "") -> Optional[Order]:
        """Place a new order"""
        # Check confidence threshold
        if confidence < self.min_confidence:
            return None
        
        # Check balance
        cost = quantity * current_price * (1 + self.slippage)
        if order_type == OrderType.BUY and cost > self.balance:
            return None
        
        # Create order
        order = Order(
            id=self.generate_order_id(),
            symbol=symbol,
            order_type=order_type,
            quantity=quantity,
            entry_price=current_price,
            stop_loss=current_price * (1 - self.stop_loss_pct) if order_type == OrderType.BUY else current_price * (1 + self.stop_loss_pct),
            take_profit=current_price * (1 + self.take_profit_pct) if order_type == OrderType.BUY else current_price * (1 - self.take_profit_pct),
            status=OrderStatus.OPEN,
            reason=reason
        )
        
        self.orders.append(order)
        return order
    
    def fill_order(self, order: Order, current_price: float):
        """Fill an order at current market price"""
        fill_price = current_price * (1 - self.slippage) if order.order_type == OrderType.BUY else current_price * (1 + self.slippage)
        
        order.status = OrderStatus.FILLED
        order.exit_price = fill_price
        
        # Deduct balance for buys
        if order.order_type == OrderType.BUY:
            self.balance -= fill_price * order.quantity
        
        # Create position
        self.positions[order.symbol] = Position(
            symbol=order.symbol,
            quantity=order.quantity,
            entry_price=fill_price,
            current_price=fill_price,
            unrealized_pnl=0,
            unrealized_pnl_pct=0,
            entry_timestamp=datetime.now()
        )
        
        print(f"✅ FILLED: {order.order_type.value} {order.quantity} {order.symbol} @ ${fill_price:.2f}")
        return order
    
    def close_position(self, symbol: str, current_price: float, 
                       reason: str = "Manual close") -> Optional[Order]:
        """Close an open position"""
        if symbol not in self.positions:
            return None
        
        position = self.positions[symbol]
        
        # Calculate P&L
        if position.quantity > 0:  # Long position
            pnl = (current_price - position.entry_price) * position.quantity
            pnl_pct = (current_price - position.entry_price) / position.entry_price
        else:
            pnl = (position.entry_price - current_price) * abs(position.quantity)
            pnl_pct = (position.entry_price - current_price) / position.entry_price
        
        # Create closing order
        order = Order(
            id=self.generate_order_id(),
            symbol=symbol,
            order_type=OrderType.SELL if position.quantity > 0 else OrderType.BUY,
            quantity=abs(position.quantity),
            entry_price=position.entry_price,
            exit_price=current_price,
            status=OrderStatus.CLOSED,
            pnl=pnl,
            pnl_pct=pnl_pct * 100,
            close_timestamp=datetime.now(),
            reason=reason
        )
        
        # Update balance
        self.balance += current_price * position.quantity * (1 - self.slippage)
        
        # Update stats
        self.total_pnl += pnl
        if pnl > 0:
            self.win_count += 1
        else:
            self.loss_count += 1
        
        # Remove position
        del self.positions[symbol]
        self.trade_history.append(order)
        
        print(f"🚪 CLOSED: {symbol} @ ${current_price:.2f} | P&L: ${pnl:.2f} ({pnl_pct*100:.1f}%)")
        
        return order
    
    def check_stop_loss_take_profit(self, symbol: str, current_price: float) -> Optional[Order]:
        """Check if stop loss or take profit is hit"""
        if symbol not in self.positions:
            return None
        
        position = self.positions[symbol]
        
        # Check stop loss
        if position.quantity > 0:  # Long
            if current_price <= position.entry_price * (1 - self.stop_loss_pct):
                return self.close_position(symbol, current_price, "Stop Loss")
            elif current_price >= position.entry_price * (1 + self.take_profit_pct):
                return self.close_position(symbol, current_price, "Take Profit")
        else:  # Short
            if current_price >= position.entry_price * (1 + self.stop_loss_pct):
                return self.close_position(symbol, current_price, "Stop Loss")
            elif current_price <= position.entry_price * (1 - self.take_profit_pct):
                return self.close_position(symbol, current_price, "Take Profit")
        
        return None
    
    def analyze_market(self, symbol: str, df: pd.DataFrame) -> Dict:
        """Analyze market and generate signals"""
        signals = {
            'symbol': symbol,
            'action': OrderType.HOLD,
            'confidence': 0,
            'reason': '',
            'alpha_trend': None,
            'htf': None,
            'ltf': None
        }
        
        # Calculate indicators
        at_signals = self.alpha_trend.calculate(df)
        htf_signals = self.htf_suite.calculate(df)
        ltf_signals = self.ltf_suite.calculate(df)
        
        latest_at = at_signals[-1] if at_signals else None
        latest_htf = htf_signals[-1] if htf_signals else None
        latest_ltf = ltf_signals[-1] if ltf_signals else None
        
        signals['alpha_trend'] = latest_at
        signals['htf'] = latest_htf
        signals['ltf'] = latest_ltf
        
        # Decision logic
        bullish_score = 0
        bearish_score = 0
        
        # Alpha Trend contribution
        if latest_at:
            if latest_at.trend == TrendState.BULLISH:
                bullish_score += 2
            elif latest_at.trend == TrendState.BEARISH:
                bearish_score += 2
            
            if latest_at.strength_arrow and 'green' in str(latest_at.strength_arrow):
                bullish_score += 1
            elif latest_at.strength_arrow and 'red' in str(latest_at.strength_arrow):
                bearish_score += 1
            
            if latest_at.reversal_bar == 'turquoise':
                bullish_score += 2
            elif latest_at.reversal_bar == 'yellow':
                bearish_score += 2
        
        # HTF contribution
        if latest_htf:
            if latest_htf.squeeze_breakout == 'bullish':
                bullish_score += 3
            elif latest_htf.squeeze_breakout == 'bearish':
                bearish_score += 3
        
        # LTF contribution
        if latest_ltf:
            if latest_ltf.squeeze_breakout == 'bullish':
                bullish_score += 2
            elif latest_ltf.squeeze_breakout == 'bearish':
                bearish_score += 2
        
        # Generate action
        current_price = df['close'].iloc[-1]
        
        if symbol in self.positions:
            # Already have position - check exits
            closed = self.check_stop_loss_take_profit(symbol, current_price)
            if closed:
                signals['action'] = OrderType.SELL if closed.pnl > 0 else OrderType.HOLD
                signals['reason'] = closed.reason
            else:
                signals['action'] = OrderType.HOLD
                signals['reason'] = 'Position open, no exit signal'
        else:
            # No position - check entries
            if bullish_score > bearish_score + 2:
                confidence = min(95, 50 + bullish_score * 10)
                signals['action'] = OrderType.BUY
                signals['confidence'] = confidence
                signals['reason'] = f"Bullish signal (score: {bullish_score})"
            elif bearish_score > bullish_score + 2:
                confidence = min(95, 50 + bearish_score * 10)
                signals['action'] = OrderType.SELL
                signals['confidence'] = confidence
                signals['reason'] = f"Bearish signal (score: {bearish_score})"
            else:
                signals['action'] = OrderType.HOLD
                signals['reason'] = f"No clear signal (bullish: {bullish_score}, bearish: {bearish_score})"
        
        return signals
    
    def execute_signals(self, symbol: str, df: pd.DataFrame) -> Optional[Order]:
        """Analyze market and execute trades"""
        analysis = self.analyze_market(symbol, df)
        action = analysis['action']
        current_price = df['close'].iloc[-1]
        
        if action == OrderType.HOLD:
            return None
        
        if action == OrderType.BUY:
            # Calculate position size
            stop_loss = current_price * (1 - self.stop_loss_pct)
            quantity = self.calculate_position_size(symbol, current_price, stop_loss)
            
            if quantity <= 0:
                return None
            
            # Place order
            order = self.place_order(
                symbol=symbol,
                order_type=OrderType.BUY,
                quantity=quantity,
                current_price=current_price,
                confidence=analysis['confidence'],
                reason=analysis['reason']
            )
            
            if order:
                # Fill immediately (market order simulation)
                return self.fill_order(order, current_price)
        
        elif action == OrderType.SELL:
            if symbol in self.positions:
                return self.close_position(symbol, current_price, analysis['reason'])
        
        return None
    
    def get_account_status(self) -> Dict:
        """Get current account status"""
        total_unrealized = sum(p.unrealized_pnl for p in self.positions.values())
        
        return {
            'balance': self.balance,
            'starting_balance': self.starting_balance,
            'total_pnl': self.total_pnl + total_unrealized,
            'total_pnl_pct': ((self.balance + total_unrealized) / self.starting_balance - 1) * 100,
            'open_positions': len(self.positions),
            'pending_orders': len([o for o in self.orders if o.status == OrderStatus.OPEN]),
            'completed_trades': len(self.trade_history),
            'win_rate': (self.win_count / len(self.trade_history) * 100) if self.trade_history else 0,
            'wins': self.win_count,
            'losses': self.loss_count
        }
    
    def print_status(self):
        """Print account status"""
        status = self.get_account_status()
        
        print("\n" + "="*50)
        print("📊 PAPER TRADING ACCOUNT STATUS")
        print("="*50)
        print(f"💰 Balance: ${status['balance']:,.2f}")
        print(f"📈 Total P&L: ${status['total_pnl']:,.2f} ({status['total_pnl_pct']:.2f}%)")
        print(f"🎯 Win Rate: {status['win_rate']:.1f}% ({status['wins']}W/{status['losses']}L)")
        print(f"📊 Open Positions: {status['open_positions']}")
        print(f"📋 Completed Trades: {status['completed_trades']}")
        print("="*50 + "\n")
    
    def export_report(self, filename: str = "paper_trading_report.json"):
        """Export trading report"""
        report = {
            'timestamp': datetime.now().isoformat(),
            'account': self.get_account_status(),
            'positions': {
                symbol: {
                    'quantity': pos.quantity,
                    'entry_price': pos.entry_price,
                    'current_price': pos.current_price,
                    'unrealized_pnl': pos.unrealized_pnl
                }
                for symbol, pos in self.positions.items()
            },
            'trade_history': [
                {
                    'id': trade.id,
                    'symbol': trade.symbol,
                    'type': trade.order_type.value,
                    'entry': trade.entry_price,
                    'exit': trade.exit_price,
                    'pnl': trade.pnl,
                    'pnl_pct': trade.pnl_pct,
                    'timestamp': trade.timestamp.isoformat(),
                    'close_timestamp': trade.close_timestamp.isoformat() if trade.close_timestamp else None,
                    'reason': trade.reason
                }
                for trade in self.trade_history
            ]
        }
        
        with open(filename, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"📄 Report exported to {filename}")


# Historical data fetcher
class DataFetcher:
    """Fetch historical price data for backtesting"""
    
    def __init__(self, source: str = "yfinance"):
        self.source = source
    
    def fetch(self, symbol: str, period: str = "1y", 
              interval: str = "1h") -> pd.DataFrame:
        """Fetch historical data"""
        try:
            import yfinance as yf
            
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval=interval)
            
            if df.empty:
                # Try different symbol format
                ticker = yf.Ticker(f"{symbol}=X" if "/" not in symbol else symbol)
                df = ticker.history(period=period, interval=interval)
            
            # Ensure OHLC columns
            df = df.rename(columns={
                'Open': 'open',
                'High': 'high', 
                'Low': 'low',
                'Close': 'close',
                'Volume': 'volume'
            })
            
            return df
            
        except ImportError:
            print("Install yfinance: pip install yfinance")
            # Generate sample data
            return self._generate_sample_data(symbol, 1000)
    
    def _generate_sample_data(self, symbol: str, rows: int = 1000) -> pd.DataFrame:
        """Generate sample data for testing"""
        dates = pd.date_range(end=datetime.now(), periods=rows, freq='1h')
        base_price = 50000 if 'BTC' in symbol else 3000 if 'ETH' in symbol else 100
        
        returns = np.random.randn(rows) * 0.02
        prices = base_price * np.exp(np.cumsum(returns))
        
        return pd.DataFrame({
            'open': prices + np.random.randn(rows) * base_price * 0.01,
            'high': prices * (1 + np.abs(np.random.randn(rows)) * 0.02),
            'low': prices * (1 - np.abs(np.random.randn(rows)) * 0.02),
            'close': prices,
            'volume': np.random.randint(100000, 10000000, rows)
        }, index=dates)


# Backtesting
def backtest(symbol: str, period: str = "6mo", interval: str = "1h",
             initial_balance: float = 10000) -> Dict:
    """Run backtest for a symbol"""
    
    print(f"\n🔍 Running backtest for {symbol}...")
    
    # Fetch data
    fetcher = DataFetcher()
    df = fetcher.fetch(symbol, period, interval)
    
    if df.empty:
        print(f"❌ No data for {symbol}")
        return {}
    
    print(f"📊 Loaded {len(df)} candles from {df.index[0]} to {df.index[-1]}")
    
    # Initialize trader
    trader = PaperTrader(initial_balance=initial_balance)
    
    # Run simulation
    print(f"\n🚀 Starting paper trading simulation...")
    
    for i in range(100, len(df)):  # Start from bar 100
        df_slice = df.iloc[:i+1]
        
        # Execute signals
        order = trader.execute_signals(symbol, df_slice)
        
        # Update current prices
        current_price = df['close'].iloc[i]
        if symbol in trader.positions:
            trader.positions[symbol].current_price = current_price
            trader.positions[symbol].unrealized_pnl = (current_price - trader.positions[symbol].entry_price) * trader.positions[symbol].quantity
            trader.positions[symbol].unrealized_pnl_pct = (current_price - trader.positions[symbol].entry_price) / trader.positions[symbol].entry_price * 100
        
        # Progress update
        if i % 100 == 0:
            print(f"Progress: {i}/{len(df)} bars | Balance: ${trader.balance:,.2f}")
    
    # Close any open positions at the end
    if symbol in trader.positions:
        final_price = df['close'].iloc[-1]
        trader.close_position(symbol, final_price, "End of backtest")
    
    # Results
    print(f"\n📈 BACKTEST RESULTS FOR {symbol}")
    print("="*50)
    trader.print_status()
    
    # Export
    filename = f"backtest_{symbol}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    trader.export_report(filename)
    
    return trader.get_account_status()


# Live paper trading
async def live_paper_trading(symbols: List[str], check_interval: int = 300):
    """Run live paper trading with periodic checks"""
    
    trader = PaperTrader()
    fetcher = DataFetcher()
    
    print(f"\n🚀 Starting LIVE PAPER TRADING")
    print(f"Symbols: {symbols}")
    print(f"Check interval: {check_interval} seconds")
    print("="*50)
    
    while True:
        for symbol in symbols:
            try:
                # Fetch latest data
                df = fetcher.fetch(symbol, period="1d", interval="1h")
                
                if df.empty:
                    continue
                
                # Execute signals
                order = trader.execute_signals(symbol, df)
                
                # Status update
                status = trader.get_account_status()
                print(f"[{datetime.now().strftime('%H:%M:%S')}] {symbol}: Balance ${status['balance']:,.2f} | P&L: ${status['total_pnl']:,.2f}")
                
            except Exception as e:
                print(f"Error with {symbol}: {e}")
        
        # Print full status every hour
        if datetime.now().minute == 0:
            trader.print_status()
        
        await asyncio.sleep(check_interval)


if __name__ == "__main__":
    import sys
    
    # Parse arguments
    mode = sys.argv[1] if len(sys.argv) > 1 else "backtest"
    
    if mode == "backtest":
        symbol = sys.argv[2] if len(sys.argv) > 2 else "BTCUSDT"
        results = backtest(symbol)
        print(f"\n✅ Backtest complete: {symbol}")
    elif mode == "live":
        symbols = sys.argv[2:] if len(sys.argv) > 2 else ["BTCUSDT", "ETHUSDT"]
        print("Live mode requires async - run with: python3 paper_trading.py")
    else:
        print("Usage: python3 paper_trading.py [backtest|live] [symbols...]")
