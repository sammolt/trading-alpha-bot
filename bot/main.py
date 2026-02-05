"""
Trading Alpha Bot - Main Scanner
Real-time scanning and alert generation
"""

import yaml
import time
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional
import pandas as pd
import asyncio

from indicators.alpha_trend import AlphaTrendIndicator, SignalType, TrendState
from indicators.htf_ltf_suite import HTFLTFIndicator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TradingAlphaBot:
    """
    Main Trading Alpha Bot
    Combines Alpha Trend + HTF/LTF for multi-timeframe confirmation
    """
    
    def __init__(self, config_path="config.yaml"):
        with open(config_path) as f:
            self.config = yaml.safe_load(f)
        
        # Indicators
        self.alpha_trend = AlphaTrendIndicator()
        self.htf_suite = HTFLTFIndicator(htf_mode=True)
        self.ltf_suite = HTFLTFIndicator(htf_mode=False)
        
        # Alert channels
        self.telegram_enabled = self.config.get('telegram', {}).get('enabled', False)
        self.discord_enabled = self.config.get('discord', {}).get('enabled', False)
        self.email_enabled = self.config.get('email', {}).get('enabled', False)
        
        # State
        self.active_signals: Dict[str, List] = {}
        self.last_scan = {}
    
    async def scan_symbol(self, symbol: str, df: pd.DataFrame) -> Dict:
        """Scan a symbol for all signals"""
        signals = {
            'symbol': symbol,
            'timestamp': datetime.now(),
            'alpha_trend': None,
            'htf': None,
            'ltf': None,
            'combined': None,
            'action': None,
            'confidence': 0
        }
        
        # Calculate Alpha Trend
        try:
            at_signals = self.alpha_trend.calculate(df)
            if at_signals:
                signals['alpha_trend'] = at_signals[-1]
        except Exception as e:
            logger.error(f"Alpha Trend error for {symbol}: {e}")
        
        # Calculate HTF
        try:
            htf_signals = self.htf_suite.calculate(df)
            if htf_signals:
                signals['htf'] = htf_signals[-1]
        except Exception as e:
            logger.error(f"HTF error for {symbol}: {e}")
        
        # Calculate LTF
        try:
            ltf_signals = self.ltf_suite.calculate(df)
            if ltf_signals:
                signals['ltf'] = ltf_signals[-1]
        except Exception as e:
            logger.error(f"LTF error for {symbol}: {e}")
        
        # Combine signals
        signals['combined'] = self._combine_signals(signals)
        signals['action'], signals['confidence'] = self._generate_action(signals)
        
        return signals
    
    def _combine_signals(self, signals: Dict) -> Dict:
        """Combine multi-timeframe signals"""
        combined = {
            'bullish_count': 0,
            'bearish_count': 0,
            'squeeze_count': 0,
            'reversals': [],
            'trend': 'neutral',
            'momentum': 'neutral'
        }
        
        # Alpha Trend contribution
        at = signals.get('alpha_trend')
        if at:
            if at.trend == TrendState.BULLISH:
                combined['bullish_count'] += 2
            elif at.trend == TrendState.BEARISH:
                combined['bearish_count'] += 2
            
            if at.reversal_bar:
                combined['reversals'].append(at.reversal_bar)
            
            if at.strength_arrow:
                if 'green' in at.strength_arrow:
                    combined['bullish_count'] += 1
                elif 'red' in at.strength_arrow:
                    combined['bearish_count'] += 1
        
        # HTF contribution
        htf = signals.get('htf')
        if htf:
            if htf.squeeze_breakout == 'bullish':
                combined['bullish_count'] += 3
                combined['squeeze_count'] += 1
            elif htf.squeeze_breakout == 'bearish':
                combined['bearish_count'] += 3
                combined['squeeze_count'] += 1
            
            if htf.trend.value:
                combined['trend'] = htf.trend.value
        
        # LTF contribution
        ltf = signals.get('ltf')
        if ltf:
            if ltf.squeeze_breakout == 'bullish':
                combined['bullish_count'] += 2
                combined['squeeze_count'] += 1
            elif ltf.squeeze_breakout == 'bearish':
                combined['bearish_count'] += 2
                combined['squeeze_count'] += 1
        
        return combined
    
    def _generate_action(self, signals: Dict) -> Tuple[Optional[str], float]:
        """Generate final trading action"""
        combined = signals.get('combined', {})
        
        bullish = combined.get('bullish_count', 0)
        bearish = combined.get('bearish_count', 0)
        squeezes = combined.get('squeeze_count', 0)
        
        # Squeeze breakout = highest conviction
        if squeezes > 0:
            if bullish > bearish:
                return "STRONG_BUY", min(95, 60 + bullish * 5 + squeezes * 10)
            else:
                return "STRONG_SELL", min(95, 60 + bearish * 5 + squeezes * 10)
        
        # Bullish reversal
        if 'turquoise' in combined.get('reversals', []):
            return "BUY", 75
        
        # Bearish reversal
        if 'yellow' in combined.get('reversals', []):
            return "SELL", 75
        
        # Trend following
        if bullish > bearish + 1:
            return "BUY", min(80, 50 + bullish * 5)
        elif bearish > bullish + 1:
            return "SELL", min(80, 50 + bearish * 5)
        
        return "WATCH", 50
    
    async def send_alert(self, symbol: str, signals: Dict):
        """Send alerts via configured channels"""
        action = signals.get('action')
        confidence = signals.get('confidence', 0)
        
        if not action or action == "WATCH":
            return
        
        message = self._format_alert(symbol, signals)
        
        # Telegram
        if self.telegram_enabled:
            try:
                await self._send_telegram(message)
            except Exception as e:
                logger.error(f"Telegram error: {e}")
        
        # Discord
        if self.discord_enabled:
            try:
                await self._send_discord(message)
            except Exception as e:
                logger.error(f"Discord error: {e}")
        
        # Email
        if self.email_enabled:
            try:
                self._send_email(symbol, message)
            except Exception as e:
                logger.error(f"Email error: {e}")
    
    def _format_alert(self, symbol: str, signals: Dict) -> str:
        """Format alert message"""
        action = signals.get('action')
        confidence = signals.get('confidence', 0)
        
        emoji = {
            "STRONG_BUY": "🚀",
            "BUY": "🟢",
            "STRONG_SELL": "📉",
            "SELL": "🔴",
            "WATCH": "👀"
        }.get(action, "📊")
        
        message = f"""
{emoji} **{symbol}** {action} ({confidence}% confidence)

📊 *Alpha Trend:* {signals.get('alpha_trend', 'N/A')}
📈 *HTF:* {signals.get('htf', 'N/A')}
⚡ *LTF:* {signals.get('ltf', 'N/A')}

⏰ {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
        """.strip()
        
        return message
    
    async def _send_telegram(self, message: str):
        """Send Telegram alert"""
        import aiohttp
        
        token = self.config['telegram']['token']
        chat_id = self.config['telegram']['chat_id']
        
        async with aiohttp.ClientSession() as session:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            data = {
                'chat_id': chat_id,
                'text': message,
                'parse_mode': 'Markdown'
            }
            async with session.post(url, data=data) as resp:
                if resp.status != 200:
                    logger.error(f"Telegram failed: {await resp.text()}")
    
    async def _send_discord(self, message: str):
        """Send Discord webhook"""
        import aiohttp
        
        webhook = self.config['discord']['webhook_url']
        
        async with aiohttp.ClientSession() as session:
            data = {'content': message}
            async with session.post(webhook, json=data) as resp:
                if resp.status not in [200, 204]:
                    logger.error(f"Discord failed: {await resp.text()}")
    
    def _send_email(self, symbol: str, message: str):
        """Send email alert"""
        import smtplib
        from email.mime.text import MIMEText
        
        smtp = self.config['email']
        
        msg = MIMEText(message)
        msg['Subject'] = f"🚨 {symbol} Trading Signal"
        msg['From'] = smtp['from_email']
        msg['To'] = smtp['to_email']
        
        with smtplib.SMTP(smtp['smtp_server'], smtp['smtp_port']) as server:
            server.starttls()
            server.login(smtp['username'], smtp['password'])
            server.send_message(msg)
    
    async def run_scan_loop(self, symbols: List[str], data_source, interval: int = 300):
        """Main scanning loop"""
        logger.info(f"Starting scan loop for {len(symbols)} symbols")
        
        while True:
            for symbol in symbols:
                try:
                    # Get data
                    df = data_source.get_data(symbol, interval * 2)
                    
                    # Scan
                    signals = await self.scan_symbol(symbol, df)
                    
                    # Store
                    if symbol not in self.active_signals:
                        self.active_signals[symbol] = []
                    self.active_signals[symbol].append(signals)
                    
                    # Alert if new signal
                    action = signals.get('action')
                    if action and action not in ["WATCH", None]:
                        await self.send_alert(symbol, signals)
                    
                    self.last_scan[symbol] = datetime.now()
                    
                except Exception as e:
                    logger.error(f"Error scanning {symbol}: {e}")
            
            await asyncio.sleep(interval)


# Risk management module
class RiskManager:
    """Position sizing and risk management"""
    
    def __init__(self, config):
        self.max_risk_per_trade = config.get('max_risk_per_trade', 0.02)  # 2%
        self.max_positions = config.get('max_positions', 5)
        self.stop_loss_pct = config.get('stop_loss_pct', 0.05)  # 5%
        self.take_profit_pct = config.get('take_profit_pct', 0.15)  # 15%
    
    def calculate_position_size(self, capital: float, entry: float, 
                                stop_loss: float) -> float:
        """Calculate position size based on risk"""
        risk_amount = capital * self.max_risk_per_trade
        risk_per_unit = abs(entry - stop_loss)
        
        if risk_per_unit == 0:
            return 0
        
        position_size = risk_amount / risk_per_unit
        return min(position_size, capital / entry)  # Max 100% of capital
    
    def calculate_levels(self, entry: float, direction: str) -> Dict:
        """Calculate stop loss and take profit levels"""
        if direction == "BUY":
            stop_loss = entry * (1 - self.stop_loss_pct)
            take_profit = entry * (1 + self.take_profit_pct)
        else:
            stop_loss = entry * (1 + self.stop_loss_pct)
            take_profit = entry * (1 - self.take_profit_pct)
        
        return {
            'entry': entry,
            'stop_loss': stop_loss,
            'take_profit': take_profit,
            'risk_reward': self.take_profit_pct / self.stop_loss_pct
        }


# Configuration file template
CONFIG_TEMPLATE = """
# Trading Alpha Bot Configuration

# Alert Channels
telegram:
  enabled: true
  token: "YOUR_TELEGRAM_BOT_TOKEN"
  chat_id: "YOUR_CHAT_ID"

discord:
  enabled: false
  webhook_url: "YOUR_DISCORD_WEBHOOK_URL"

email:
  enabled: false
  smtp_server: "smtp.gmail.com"
  smtp_port: 587
  username: "your@email.com"
  password: "your_password"
  from_email: "bot@yourdomain.com"
  to_email: "trader@yourdomain.com"

# Risk Management
risk:
  max_risk_per_trade: 0.02  # 2% of capital per trade
  max_positions: 5          # Max concurrent positions
  stop_loss_pct: 0.05      # 5% stop loss
  take_profit_pct: 0.15     # 15% take profit

# Scanning
symbols:
  - BTCUSDT
  - ETHUSDT
  - SOLUSDT
  - XRPUSDT
  - ADAUSDT

# Data Source (configure one)
exchange:
  name: "binance"  # binance, coinbase, etc.
  api_key: "YOUR_API_KEY"
  api_secret: "YOUR_API_SECRET"
"""


if __name__ == "__main__":
    import sys
    
    # Create config if not exists
    if not Path("config.yaml").exists():
        Path("config.yaml").write_text(CONFIG_TEMPLATE)
        print("Created config.yaml - Please configure and restart")
        sys.exit(0)
    
    # Load config
    with open("config.yaml") as f:
        config = yaml.safe_load(f)
    
    # Initialize
    bot = TradingAlphaBot()
    risk = RiskManager(config.get('risk', {}))
    
    # Demo scan
    print("Trading Alpha Bot initialized")
    print("\n📊 Available Commands:")
    print("  /scan <symbol>  - Scan a symbol")
    print("  /signals        - View active signals")
    print("  /status         - Bot status")
    print("  /exit           - Stop bot")
