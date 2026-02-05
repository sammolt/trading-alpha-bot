"""
Alpha Trend Indicator
Implements Trading Alpha™ Alpha Trend strategy
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass
from enum import Enum
from typing import Optional, Tuple, List

class TrendState(Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"

class SignalType(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    WARNING = "WARNING"

@dataclass
class AlphaTrendSignal:
    type: SignalType
    confidence: float  # 0-100
    trend: TrendState
    micro_dot: Optional[str]  # green, red, None
    macro_bar: Optional[str]  # green, red, None
    strength_arrow: Optional[str]  # green_large, red_large, None
    reversal_bar: Optional[str]  # turquoise, yellow, None
    topping_bar: bool
    timestamp: pd.Timestamp
    description: str

class AlphaTrendIndicator:
    """
    Alpha Trend Suite Implementation
    
    Key Components:
    - Micro Trend Dots: Early trend change signals
    - Macro Trend Bars: Strong trend identification
    - Strength/Weakness Arrows: Trend continuation
    - Reversal Candles: Potential reversals
    - Topping Signals: Local top detection
    """
    
    def __init__(self, 
                 micro_trend_period: int = 9,
                 macro_trend_period: int = 21,
                 reversal_confirm_bars: int = 2):
        self.micro_period = micro_trend_period
        self.macro_period = macro_trend_period
        self.confirm_bars = reversal_confirm_bars
    
    def calculate(self, df: pd.DataFrame) -> List[AlphaTrendSignal]:
        """Calculate Alpha Trend signals"""
        signals = []
        
        # Calculate components
        micro_dots = self._micro_trend_dots(df)
        macro_bars = self._macro_trend_bars(df)
        strength_arrows = self._strength_arrows(df)
        reversal_bars = self._reversal_candles(df)
        topping_bars = self._topping_signals(df)
        
        # Combine signals
        for i in range(len(df)):
            signal = self._combine_signals(
                df.iloc[i],
                micro_dots[i] if i < len(micro_dots) else None,
                macro_bars[i] if i < len(macro_bars) else None,
                strength_arrows[i] if i < len(strength_arrows) else None,
                reversal_bars[i] if i < len(reversal_bars) else None,
                topping_bars[i] if i < len(topping_bars) else None
            )
            if signal:
                signals.append(signal)
        
        return signals
    
    def _micro_trend_dots(self, df: pd.DataFrame) -> List[Optional[str]]:
        """
        Micro Trend Dots - Earliest signal of trend change
        Green dot = Potential bullish change
        Red dot = Potential bearish change
        """
        close = df['close'].values
        ema_fast = pd.Series(close).ewm(span=self.micro_period).mean()
        ema_slow = pd.Series(close).ewm(span=self.micro_period * 2).mean()
        
        dots = []
        for i in range(len(close)):
            if i < self.micro_period:
                dots.append(None)
            else:
                if ema_fast.iloc[i] > ema_slow.iloc[i]:
                    dots.append('green')
                elif ema_fast.iloc[i] < ema_slow.iloc[i]:
                    dots.append('red')
                else:
                    dots.append(None)
        return dots
    
    def _macro_trend_bars(self, df: pd.DataFrame) -> List[Optional[str]]:
        """
        Macro Trend Bars - Strong trend identification
        Green bar = Bullish trend intact
        Red bar = Bearish trend intact
        """
        high = df['high'].values
        low = df['low'].values
        close = df['close'].values
        
        bars = []
        sma = pd.Series(close).rolling(window=self.macro_period).mean()
        
        for i in range(len(close)):
            if i < self.macro_period:
                bars.append(None)
            else:
                if close[i] > sma.iloc[i]:
                    bars.append('green')
                elif close[i] < sma.iloc[i]:
                    bars.append('red')
                else:
                    bars.append(None)
        return bars
    
    def _strength_arrows(self, df: pd.DataFrame) -> List[Optional[str]]:
        """
        Strength/Weakness Arrows - Trend continuation
        Large Green = Confirmed strength
        Large Red = Confirmed weakness
        """
        close = df['close'].values
        volume = df.get('volume', pd.Series([1000000]*len(close))).values
        
        # Price momentum
        momentum = pd.Series(close).pct_change(periods=5).values
        volume_ma = pd.Series(volume).rolling(window=20).mean().values
        
        arrows = []
        for i in range(len(close)):
            if i < 20:
                arrows.append(None)
            else:
                if momentum[i] > 0.02 and volume[i] > volume_ma[i]:
                    arrows.append('green_large')
                elif momentum[i] < -0.02 and volume[i] > volume_ma[i]:
                    arrows.append('red_large')
                else:
                    arrows.append(None)
        return arrows
    
    def _reversal_candles(self, df: pd.DataFrame) -> List[Optional[str]]:
        """
        Reversal Candles - Potential reversal signals
        Turquoise "R" bar = Bullish reversal
        Yellow "R" bar = Bearish reversal
        """
        close = df['close'].values
        open_ = df['open'].values
        high = df['high'].values
        low = df['low'].values
        
        reversals = []
        for i in range(len(close)):
            body = abs(close[i] - open_[i])
            range_ = high[i] - low[i]
            
            if range_ == 0:
                reversals.append(None)
                continue
            
            body_pct = body / range_
            
            # Strong reversal candle conditions
            if close[i] > open_[i]:  # Bullish candle
                # Small body, large range, extreme move
                if body_pct < 0.3:  # Small body
                    reversals.append('turquoise')
                else:
                    reversals.append(None)
            elif close[i] < open_[i]:  # Bearish candle
                if body_pct < 0.3:
                    reversals.append('yellow')
                else:
                    reversals.append(None)
            else:
                reversals.append(None)
        
        return reversals
    
    def _topping_signals(self, df: pd.DataFrame) -> List[bool]:
        """
        Topping Signals - Local top detection
        Orange bar with "T" label
        """
        high = df['high'].values
        close = df['close'].values
        
        # Find local tops
        rolling_high = pd.Series(high).rolling(window=10).max()
        rolling_high_prev = pd.Series(high).shift(5).rolling(window=10).max()
        
        tops = []
        for i in range(len(high)):
            if i < 10:
                tops.append(False)
            else:
                # Price near recent high but closing lower
                if (high[i] >= rolling_high.iloc[i] * 0.99 and 
                    close[i] < close[i-5]):
                    tops.append(True)
                else:
                    tops.append(False)
        
        return tops
    
    def _combine_signals(self, 
                        candle,
                        micro_dot: Optional[str],
                        macro_bar: Optional[str],
                        strength_arrow: Optional[str],
                        reversal_bar: Optional[str],
                        topping_bar: bool) -> Optional[AlphaTrendSignal]:
        """Combine all signals for final decision"""
        
        # Skip if not enough data
        if not any([micro_dot, macro_bar, strength_arrow, reversal_bar, topping_bar]):
            return None
        
        timestamp = candle.get('timestamp', pd.Timestamp.now())
        
        # Priority 1: Topping signal
        if topping_bar:
            return AlphaTrendSignal(
                type=SignalType.WARNING,
                confidence=70,
                trend=TrendState.BEARISH if macro_bar == 'red' else TrendState.NEUTRAL,
                micro_dot=micro_dot,
                macro_bar=macro_bar,
                strength_arrow=strength_arrow,
                reversal_bar=reversal_bar,
                topping_bar=True,
                timestamp=timestamp,
                description="⚠️ Local Top Detected - Consider taking profits"
            )
        
        # Priority 2: Reversal signals
        if reversal_bar == 'turquoise':
            return AlphaTrendSignal(
                type=SignalType.BUY,
                confidence=75,
                trend=TrendState.BULLISH,
                micro_dot=micro_dot,
                macro_bar=macro_bar,
                strength_arrow=strength_arrow,
                reversal_bar=reversal_bar,
                topping_bar=False,
                timestamp=timestamp,
                description="🟢 Bullish Reversal Candle - Potential bottom"
            )
        
        if reversal_bar == 'yellow':
            return AlphaTrendSignal(
                type=SignalType.SELL,
                confidence=75,
                trend=TrendState.BEARISH,
                micro_dot=micro_dot,
                macro_bar=macro_bar,
                strength_arrow=strength_arrow,
                reversal_bar=reversal_bar,
                topping_bar=False,
                timestamp=timestamp,
                description="🔴 Bearish Reversal Candle - Potential top"
            )
        
        # Priority 3: Trend continuation
        if strength_arrow == 'green_large':
            return AlphaTrendSignal(
                type=SignalType.HOLD,
                confidence=80,
                trend=TrendState.BULLISH,
                micro_dot=micro_dot,
                macro_bar=macro_bar,
                strength_arrow=strength_arrow,
                reversal_bar=None,
                topping_bar=False,
                timestamp=timestamp,
                description="💪 Confirmed Strength - Hold long positions"
            )
        
        if strength_arrow == 'red_large':
            return AlphaTrendSignal(
                type=SignalType.HOLD,
                confidence=80,
                trend=TrendState.BEARISH,
                micro_dot=micro_dot,
                macro_bar=macro_bar,
                strength_arrow=strength_arrow,
                reversal_bar=None,
                topping_bar=False,
                timestamp=timestamp,
                description="📉 Confirmed Weakness - Hold short positions"
            )
        
        # Priority 4: Basic trend
        if macro_bar == 'green':
            return AlphaTrendSignal(
                type=SignalType.HOLD,
                confidence=60,
                trend=TrendState.BULLISH,
                micro_dot=micro_dot,
                macro_bar=macro_bar,
                strength_arrow=None,
                reversal_bar=None,
                topping_bar=False,
                timestamp=timestamp,
                description="🟢 Bullish Trend Intact"
            )
        
        if macro_bar == 'red':
            return AlphaTrendSignal(
                type=SignalType.HOLD,
                confidence=60,
                trend=TrendState.BEARISH,
                micro_dot=micro_dot,
                macro_bar=macro_bar,
                strength_arrow=None,
                reversal_bar=None,
                topping_bar=False,
                timestamp=timestamp,
                description="🔴 Bearish Trend Intact"
            )
        
        return None


# Example usage
if __name__ == "__main__":
    # Create sample data
    import numpy as np
    import pandas as pd
    
    dates = pd.date_range(start='2024-01-01', periods=100, freq='1h')
    prices = 50000 + np.cumsum(np.random.randn(100) * 100)
    
    df = pd.DataFrame({
        'timestamp': dates,
        'open': prices - np.random.randn(100) * 50,
        'high': prices + np.random.randn(100) * 100,
        'low': prices - np.random.randn(100) * 100,
        'close': prices,
        'volume': np.random.randint(100000, 1000000, 100)
    })
    
    # Calculate signals
    indicator = AlphaTrendIndicator()
    signals = indicator.calculate(df)
    
    for sig in signals[-5:]:
        print(f"{sig.timestamp}: {sig.type.value} - {sig.description}")
