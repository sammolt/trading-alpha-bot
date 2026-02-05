"""
HTF/LTF Suite Indicator
High Time Frame / Low Time Frame Volatility Squeeze Breakout Detection
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass
from typing import Optional, List, Tuple
from enum import Enum

class TrendType(Enum):
    UPTREND = "uptrend"
    DOWNTREND = "downtrend"
    NEUTRAL = "neutral"

class MomentumType(Enum):
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"

class OverboughtOversold(Enum):
    OVERBOUGHT = "overbought"
    OVERSOLD = "oversold"
    NEUTRAL = "neutral"

@dataclass
class HTFLTFSignal:
    timeframe: str  # HTF or LTF
    trend: TrendType
    momentum: MomentumType
    squeeze: bool  # True = in squeeze
    squeeze_breakout: Optional[str]  # 'bullish', 'bearish', None
    overbought_oversold: OverboughtOversold
    confidence: float
    description: str
    timestamp: pd.Timestamp

class HTFLTFIndicator:
    """
    HTF/LTF Suite Implementation
    
    Key Features:
    - Volatility Squeeze Detection
    - Squeeze Breakout Signals
    - Trend Bars (White/Grey)
    - Momentum Bars (Green/Red)
    - 8/9 Overbought/Oversold Levels
    """
    
    def __init__(self, 
                 htf_mode: bool = True,
                 squeeze_period: int = 20,
                 bb_period: int = 20,
                 bb_std: float = 2.0,
                 kc_period: int = 20,
                 kc_mult: float = 1.5):
        
        self.htf_mode = htf_mode  # True = HTF, False = LTF
        self.squeeze_period = squeeze_period
        self.bb_period = bb_period
        self.bb_std = bb_std
        self.kc_period = kc_period
        self.kc_mult = kc_mult
    
    def calculate(self, df: pd.DataFrame) -> List[HTFLTFSignal]:
        """Calculate HTF/LTF signals"""
        signals = []
        
        # Calculate components
        squeeze_state = self._detect_squeeze(df)
        trend_bars = self._trend_bars(df)
        momentum_bars = self._momentum_bars(df)
        oo_levels = self._overbought_oversold(df)
        squeeze_breakout = self._squeeze_breakout(df, squeeze_state)
        
        for i in range(len(df)):
            signal = self._create_signal(
                df.iloc[i],
                squeeze_state[i],
                trend_bars[i],
                momentum_bars[i],
                oo_levels[i],
                squeeze_breakout[i]
            )
            if signal:
                signals.append(signal)
        
        return signals
    
    def _detect_squeeze(self, df: pd.DataFrame) -> List[bool]:
        """
        Detect volatility squeeze (Bollinger Bands inside Keltner Channels)
        BB inside KC = Squeeze = Explosive move coming
        """
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        
        # Bollinger Bands
        bb_ma = pd.Series(close).rolling(window=self.bb_period).mean()
        bb_std = pd.Series(close).rolling(window=self.bb_period).std()
        bb_upper = bb_ma + (bb_std * self.bb_std)
        bb_lower = bb_ma - (bb_std * self.bb_std)
        
        # Keltner Channels
        kc_ma = pd.Series(close).rolling(window=self.kc_period).mean()
        kc_range = pd.Series(high - low).rolling(window=self.kc_period).mean()
        kc_upper = kc_ma + (kc_range * self.kc_mult)
        kc_lower = kc_ma - (kc_range * self.kc_mult)
        
        # Squeeze = BB inside KC
        squeezes = []
        for i in range(len(close)):
            if i < max(self.bb_period, self.kc_period):
                squeezes.append(False)
            else:
                if (bb_upper.iloc[i] < kc_upper.iloc[i] and 
                    bb_lower.iloc[i] > kc_lower.iloc[i]):
                    squeezes.append(True)
                else:
                    squeezes.append(False)
        
        return squeezes
    
    def _squeeze_breakout(self, df: pd.DataFrame, 
                          squeeze_state: List[bool]) -> List[Optional[str]]:
        """
        Detect breakout from squeeze
        """
        close = df['close'].values
        
        breakouts = []
        for i in range(len(close)):
            if i < 1:
                breakouts.append(None)
                continue
            
            # Previous candle was in squeeze
            if squeeze_state[i-1]:
                if close[i] > close[i-1]:
                    breakouts.append('bullish')
                elif close[i] < close[i-1]:
                    breakouts.append('bearish')
                else:
                    breakouts.append(None)
            else:
                breakouts.append(None)
        
        return breakouts
    
    def _trend_bars(self, df: pd.DataFrame) -> List[Optional[TrendType]]:
        """
        Trend Bars - White (Uptrend) / Grey (Downtrend)
        Based on moving averages
        """
        close = df['close'].values
        
        # Faster MA vs slower MA
        fast_ma = pd.Series(close).ewm(span=9).mean()
        slow_ma = pd.Series(close).ewm(span=21).mean()
        
        trends = []
        for i in range(len(close)):
            if i < 21:
                trends.append(None)
            else:
                if fast_ma.iloc[i] > slow_ma.iloc[i]:
                    trends.append(TrendType.UPTREND)
                elif fast_ma.iloc[i] < slow_ma.iloc[i]:
                    trends.append(TrendType.DOWNTREND)
                else:
                    trends.append(TrendType.NEUTRAL)
        
        return trends
    
    def _momentum_bars(self, df: pd.DataFrame) -> List[Optional[MomentumType]]:
        """
        Momentum Bars - Green (Bullish) / Red (Bearish)
        Indicates momentum before trend changes
        """
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        
        # RSI-like momentum
        delta = pd.Series(close).diff()
        gain = delta.where(delta > 0, 0)
        loss = (-delta).where(delta < 0, 0)
        
        avg_gain = gain.rolling(window=14).mean()
        avg_loss = loss.rolling(window=14).mean()
        
        rs = avg_gain / avg_loss
        rsi = 100 - (100 / (1 + rs))
        
        momentum = []
        for i in range(len(close)):
            if i < 14:
                momentum.append(None)
            else:
                if rsi.iloc[i] > 60:
                    momentum.append(MomentumType.BULLISH)
                elif rsi.iloc[i] < 40:
                    momentum.append(MomentumType.BEARISH)
                else:
                    momentum.append(MomentumType.NEUTRAL)
        
        return momentum
    
    def _overbought_oversold(self, df: pd.DataFrame) -> List[OverboughtOversold]:
        """
        8/9 Signals - Overbought/Oversold detection
        Based on Williams %R or similar
        """
        close = df['close'].values
        high = df['high'].values
        low = df['low'].values
        
        # Williams %R
        highest_high = pd.Series(high).rolling(window=14).max()
        lowest_low = pd.Series(low).rolling(window=14).min()
        
        williams_r = -100 * (highest_high - close) / (highest_high - lowest_low)
        
        oo = []
        for i in range(len(close)):
            if i < 14:
                oo.append(OverboughtOversold.NEUTRAL)
            else:
                if williams_r.iloc[i] >= -20:  # 8/9 overbought
                    oo.append(OverboughtOversold.OVERBOUGHT)
                elif williams_r.iloc[i] <= -80:  # 8/9 oversold
                    oo.append(OverboughtOversold.OVERSOLD)
                else:
                    oo.append(OverboughtOversold.NEUTRAL)
        
        return oo
    
    def _create_signal(self,
                       candle,
                       squeeze: bool,
                       trend: Optional[TrendType],
                       momentum: Optional[MomentumType],
                       oo_level: OverboughtOversold,
                       breakout: Optional[str]) -> Optional[HTFLTFSignal]:
        """Combine all HTF/LTF components into signal"""
        
        timeframe = "HTF" if self.htf_mode else "LTF"
        timestamp = candle.get('timestamp', pd.Timestamp.now())
        
        # Squeeze breakout = Highest conviction signal
        if breakout:
            confidence = 90 if squeeze else 70
            
            if breakout == 'bullish':
                return HTFLTFSignal(
                    timeframe=timeframe,
                    trend=trend or TrendType.UPTREND,
                    momentum=MomentumType.BULLISH,
                    squeeze=True,
                    squeeze_breakout='bullish',
                    overbought_oversold=oo_level,
                    confidence=confidence,
                    description=f"🚀 {timeframe} BULLISH SQUEEZE BREAKOUT",
                    timestamp=timestamp
                )
            else:
                return HTFLTFSignal(
                    timeframe=timeframe,
                    trend=trend or TrendType.DOWNTREND,
                    momentum=MomentumType.BEARISH,
                    squeeze=True,
                    squeeze_breakout='bearish',
                    overbought_oversold=oo_level,
                    confidence=confidence,
                    description=f"📉 {timeframe} BEARISH SQUEEZE BREAKOUT",
                    timestamp=timestamp
                )
        
        # In squeeze = Warning
        if squeeze:
            return HTFLTFSignal(
                timeframe=timeframe,
                trend=trend or TrendType.NEUTRAL,
                momentum=momentum or MomentumType.NEUTRAL,
                squeeze=True,
                squeeze_breakout=None,
                overbought_oversold=oo_level,
                confidence=50,
                description=f"⚡ {timeframe} SQUEEZE DETECTED - Watch for breakout",
                timestamp=timestamp
            )
        
        # 8/9 signals
        if oo_level == OverboughtOversold.OVERBOUGHT:
            return HTFLTFSignal(
                timeframe=timeframe,
                trend=trend or TrendType.NEUTRAL,
                momentum=momentum or MomentumType.BEARISH,
                squeeze=False,
                squeeze_breakout=None,
                overbought_oversold=OverboughtOversold.OVERBOUGHT,
                confidence=65,
                description=f"🔴 {timeframe} OVERBOUGHT (8/9) - Risk of reversal",
                timestamp=timestamp
            )
        
        if oo_level == OverboughtOversold.OVERSOLD:
            return HTFLTFSignal(
                timeframe=timeframe,
                trend=trend or TrendType.NEUTRAL,
                momentum=momentum or MomentumType.BULLISH,
                squeeze=False,
                squeeze_breakout=None,
                overbought_oversold=OverboughtOversold.OVERSOLD,
                confidence=65,
                description=f"🟢 {timeframe} OVERSOLD (9/9) - Bounce opportunity",
                timestamp=timestamp
            )
        
        return None


# Example usage
if __name__ == "__main__":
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
    
    # HTF signals
    htf = HTFLTFIndicator(htf_mode=True)
    htf_signals = htf.calculate(df)
    
    # LTF signals  
    ltf = HTFLTFIndicator(htf_mode=False)
    ltf_signals = ltf.calculate(df)
    
    print(f"HTF Signals: {len(htf_signals)}")
    print(f"LTF Signals: {len(ltf_signals)}")
    
    for sig in htf_signals[-5:]:
        print(f"{sig.timestamp}: {sig.description}")
