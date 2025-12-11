"""
Telegram Notifier
Sends trading signals and alerts via Telegram bot
"""

import requests
from typing import Optional, List
import logging
from datetime import datetime

from ..config.settings import TelegramConfig
from ..core.types import TradingSignal, Trade, SignalSide, TradeStatus

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """
    Telegram bot for trading notifications
    
    Sends:
    - New signal alerts
    - Trade entry confirmations
    - Trade exit notifications
    - Performance summaries
    - System errors
    """
    
    def __init__(self, config: TelegramConfig):
        """
        Args:
            config: Telegram configuration
        """
        self.config = config
        self.bot_token = config.bot_token
        self.chat_id = config.chat_id
        self.enabled = config.enabled and bool(self.bot_token) and bool(self.chat_id)
        
        if not self.enabled:
            logger.warning("⚠️ Telegram notifications disabled (missing config)")
        else:
            logger.info(f"✅ Telegram notifier initialized")
    
    def _send_message(
        self,
        text: str,
        parse_mode: str = "HTML",
        disable_notification: bool = False
    ) -> bool:
        """
        Send message via Telegram Bot API
        
        Args:
            text: Message text
            parse_mode: HTML or Markdown
            disable_notification: Silent notification
            
        Returns:
            True if successful
        """
        if not self.enabled:
            return False
        
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
            "disable_notification": disable_notification
        }
        
        try:
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            
            return True
            
        except requests.exceptions.RequestException as e:
            logger.error(f"❌ Telegram API error: {e}")
            return False
        except Exception as e:
            logger.error(f"❌ Error sending Telegram message: {e}")
            return False
    
    def send_signal_alert(self, signal: TradingSignal) -> bool:
        """
        Send new signal alert
        
        Args:
            signal: TradingSignal object
            
        Returns:
            True if successful
        """
        # Emoji for buy/sell
        emoji = "🟢" if signal.side == SignalSide.BUY else "🔴"
        
        # Calculate risk
        risk_pips = abs(signal.entry_price - signal.stop_loss)
        risk_pips_formatted = risk_pips * 10000  # Assume forex
        
        # Format take profits
        tp_str = "\n".join([
            f"  TP{i+1}: {tp:.5f}" for i, tp in enumerate(signal.take_profits[:3])
        ])
        
        message = f"""
{emoji} <b>NEW TRADING SIGNAL</b> {emoji}

<b>Symbol:</b> {signal.symbol}
<b>Side:</b> {signal.side.value.upper()}
<b>Entry:</b> {signal.entry_price:.5f}
<b>Stop Loss:</b> {signal.stop_loss:.5f}

<b>Take Profits:</b>
{tp_str}

<b>Risk:</b> {risk_pips_formatted:.1f} pips
<b>R:R Ratio:</b> {signal.risk_reward_ratio:.2f}
<b>Confidence:</b> {signal.confidence_score:.1f}%

<b>HTF Trend:</b> {signal.htf_trend.value.upper()}
<b>Timeframes:</b> {signal.htf_timeframe.value} / {signal.ltf_timeframe.value}

<b>Signal ID:</b> <code>{signal.signal_id}</code>

📝 {signal.notes or "No additional notes"}

<i>Generated: {datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        
        return self._send_message(message)
    
    def send_trade_entry(self, trade: Trade) -> bool:
        """
        Send trade entry confirmation
        
        Args:
            trade: Trade object
            
        Returns:
            True if successful
        """
        emoji = "✅" if trade.signal.side == SignalSide.BUY else "🔻"
        
        message = f"""
{emoji} <b>TRADE ENTERED</b>

<b>Symbol:</b> {trade.signal.symbol}
<b>Side:</b> {trade.signal.side.value.upper()}
<b>Entry Price:</b> {trade.entry_price_actual:.5f}
<b>Position Size:</b> {trade.position_size:.2f} lots
<b>Stop Loss:</b> {trade.stop_loss_current:.5f}

<b>Signal ID:</b> <code>{trade.signal.signal_id}</code>
<b>Trade ID:</b> <code>{trade.trade_id}</code>

<i>Entered: {trade.entry_time.strftime("%Y-%m-%d %H:%M:%S") if trade.entry_time else "N/A"}</i>
"""
        
        return self._send_message(message)
    
    def send_trade_exit(self, trade: Trade) -> bool:
        """
        Send trade exit notification
        
        Args:
            trade: Trade object
            
        Returns:
            True if successful
        """
        # Determine emoji based on P&L
        if trade.pnl and trade.pnl > 0:
            emoji = "💰"
            status_text = "PROFIT"
        elif trade.pnl and trade.pnl < 0:
            emoji = "❌"
            status_text = "LOSS"
        else:
            emoji = "⚪"
            status_text = "BREAK EVEN"
        
        message = f"""
{emoji} <b>TRADE CLOSED - {status_text}</b>

<b>Symbol:</b> {trade.signal.symbol}
<b>Side:</b> {trade.signal.side.value.upper()}
<b>Entry:</b> {trade.entry_price_actual:.5f}
<b>Exit:</b> {trade.exit_price:.5f}

<b>P&L:</b> ${trade.pnl:.2f} ({trade.pnl_percent:+.2f}%)
<b>Duration:</b> {trade.duration_minutes} minutes
<b>Exit Reason:</b> {trade.exit_reason or "Unknown"}

<b>Trade ID:</b> <code>{trade.trade_id}</code>

<i>Closed: {trade.exit_time.strftime("%Y-%m-%d %H:%M:%S") if trade.exit_time else "N/A"}</i>
"""
        
        return self._send_message(message)
    
    def send_performance_summary(
        self,
        period: str,
        metrics: dict
    ) -> bool:
        """
        Send performance summary
        
        Args:
            period: Period name (e.g., "Daily", "Weekly")
            metrics: Performance metrics dict
            
        Returns:
            True if successful
        """
        message = f"""
📊 <b>{period.upper()} PERFORMANCE SUMMARY</b>

<b>Trades:</b> {metrics.get('total_trades', 0)}
<b>Winners:</b> {metrics.get('winning_trades', 0)} | <b>Losers:</b> {metrics.get('losing_trades', 0)}
<b>Win Rate:</b> {metrics.get('win_rate', 0):.1f}%

<b>Total P&L:</b> ${metrics.get('total_pnl', 0):.2f}
<b>P&L %:</b> {metrics.get('total_pnl_percent', 0):+.2f}%

<b>Profit Factor:</b> {metrics.get('profit_factor', 0):.2f}
<b>Sharpe Ratio:</b> {metrics.get('sharpe_ratio', 0):.2f}
<b>Max Drawdown:</b> {metrics.get('max_drawdown_percent', 0):.1f}%

<b>Starting Balance:</b> ${metrics.get('starting_balance', 0):,.2f}
<b>Current Balance:</b> ${metrics.get('ending_balance', 0):,.2f}

<i>Report Date: {datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        
        return self._send_message(message)
    
    def send_error_alert(
        self,
        component: str,
        error_message: str,
        details: Optional[str] = None
    ) -> bool:
        """
        Send system error alert
        
        Args:
            component: Component name
            error_message: Error message
            details: Additional details
            
        Returns:
            True if successful
        """
        message = f"""
🚨 <b>SYSTEM ERROR</b>

<b>Component:</b> {component}
<b>Error:</b> {error_message}
"""
        
        if details:
            message += f"\n<b>Details:</b>\n<code>{details}</code>"
        
        message += f"\n\n<i>{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC</i>"
        
        return self._send_message(message, disable_notification=False)
    
    def send_session_start(
        self,
        symbols: List[str],
        timeframes: List[str],
        current_prices: dict,
        version: str = "2.0"
    ) -> bool:
        """
        Send session start notification with current prices
        
        Args:
            symbols: List of trading symbols
            timeframes: List of timeframes being monitored
            current_prices: Dict of symbol -> current price
            version: System version
            
        Returns:
            True if successful
        """
        # Format symbols with prices
        symbol_prices = "\n".join([
            f"  • <b>{symbol}:</b> {current_prices.get(symbol, 0):.5f}"
            for symbol in symbols
        ])
        
        # Format timeframes
        tf_str = ", ".join(timeframes)
        
        message = f"""
🚀 <b>NOVAX V{version} SESSION STARTED</b>

<b>📊 Monitoring Symbols:</b>
{symbol_prices}

<b>⏱️ Timeframes:</b> {tf_str}

<b>🎯 Strategy:</b> Multi-Timeframe SMC
<b>📈 HTF Trend:</b> 1h
<b>🎨 Structure:</b> 15m
<b>🎯 Entry:</b> 5m, 1m

System is live and scanning for opportunities...

<i>Started: {datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        return self._send_message(message)
    
    def send_price_update(
        self,
        symbol: str,
        price: float,
        change_24h: Optional[float] = None,
        high_24h: Optional[float] = None,
        low_24h: Optional[float] = None
    ) -> bool:
        """
        Send current price update
        
        Args:
            symbol: Trading symbol
            price: Current price
            change_24h: 24h price change percentage
            high_24h: 24h high
            low_24h: 24h low
            
        Returns:
            True if successful
        """
        message = f"""
💰 <b>PRICE UPDATE - {symbol}</b>

<b>Current Price:</b> {price:.5f}
"""
        
        if change_24h is not None:
            emoji = "📈" if change_24h >= 0 else "📉"
            message += f"<b>24h Change:</b> {emoji} {change_24h:+.2f}%\n"
        
        if high_24h is not None:
            message += f"<b>24h High:</b> {high_24h:.5f}\n"
        
        if low_24h is not None:
            message += f"<b>24h Low:</b> {low_24h:.5f}\n"
        
        message += f"\n<i>{datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC</i>"
        
        return self._send_message(message, disable_notification=True)
    
    def send_system_startup(self, version: str = "2.0") -> bool:
        """Send system startup notification (deprecated - use send_session_start)"""
        message = f"""
🚀 <b>NOVAX V{version} STARTED</b>

System is now running and monitoring markets.

<i>{datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        return self._send_message(message)
    
    def send_system_shutdown(self, reason: str = "Normal") -> bool:
        """Send system shutdown notification"""
        message = f"""
🛑 <b>NOVAX STOPPED</b>

<b>Reason:</b> {reason}

<i>{datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        return self._send_message(message)
    
    def send_trading_session_start(
        self,
        session_name: str,
        symbols: List[str],
        current_prices: dict,
        market_bias: str = "NEUTRAL"
    ) -> bool:
        """
        Send trading session start (Asia, London, NY)
        
        Args:
            session_name: "Asia", "London", or "New York"
            symbols: Trading symbols
            current_prices: Current prices dict
            market_bias: Market bias (BULLISH, BEARISH, NEUTRAL)
            
        Returns:
            True if successful
        """
        # Session emojis
        session_emojis = {
            "Asia": "🌏",
            "London": "🇬🇧",
            "New York": "🇺🇸"
        }
        
        emoji = session_emojis.get(session_name, "🌍")
        
        # Format prices
        price_lines = "\n".join([
            f"  💰 <b>{symbol}:</b> {current_prices.get(symbol, 0):.2f}"
            for symbol in symbols
        ])
        
        # Bias emoji
        bias_emoji = "📈" if market_bias == "BULLISH" else "📉" if market_bias == "BEARISH" else "⚖️"
        
        message = f"""
{emoji} <b>{session_name.upper()} SESSION OPENED</b>

<b>Current Prices:</b>
{price_lines}

<b>Market Bias:</b> {bias_emoji} {market_bias}

<b>Strategy Active:</b>
• Multi-timeframe analysis (1h/15m/5m/1m)
• Order Block detection
• Supply/Demand zones monitoring

Ready to catch opportunities! 🎯

<i>{datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        return self._send_message(message)
    
    def send_order_blocks_report(
        self,
        report_type: str,
        supply_zones: List[dict],
        demand_zones: List[dict],
        current_price: float,
        symbol: str = "XAU/USD"
    ) -> bool:
        """
        Send Order Block zones report (daily/weekly)
        
        Args:
            report_type: "Daily" or "Weekly"
            supply_zones: List of supply zone dicts
            demand_zones: List of demand zone dicts
            current_price: Current market price
            symbol: Trading symbol
            
        Returns:
            True if successful
        """
        
        # Format supply zones
        supply_text = ""
        for i, zone in enumerate(supply_zones[:5], 1):
            freshness = "✨" if zone.get('touches', 0) == 0 else "🔄"
            distance_pips = (zone['mid'] - current_price) * 10000
            supply_text += f"\n{i}. {freshness} {zone['low']:.2f} - {zone['high']:.2f}"
            supply_text += f"\n   Distance: {distance_pips:+.0f} pips | [{zone.get('timeframe', 'N/A')}]"
        
        # Format demand zones
        demand_text = ""
        for i, zone in enumerate(demand_zones[:5], 1):
            freshness = "✨" if zone.get('touches', 0) == 0 else "🔄"
            distance_pips = (zone['mid'] - current_price) * 10000
            demand_text += f"\n{i}. {freshness} {zone['low']:.2f} - {zone['high']:.2f}"
            demand_text += f"\n   Distance: {distance_pips:+.0f} pips | [{zone.get('timeframe', 'N/A')}]"
        
        message = f"""
📊 <b>{report_type.upper()} ORDER BLOCK REPORT</b>

<b>Symbol:</b> {symbol}
<b>Current Price:</b> 💰 {current_price:.2f}

🔴 <b>SUPPLY ZONES (Resistance):</b>
{supply_text or "   No supply zones detected"}

🟢 <b>DEMAND ZONES (Support):</b>
{demand_text or "   No demand zones detected"}

<b>Total Zones:</b> {len(supply_zones)} Supply | {len(demand_zones)} Demand

💡 <b>Trading Plan:</b>
• Watch for price reaction at these zones
• Look for rejection/bounce patterns
• Confirm with multi-timeframe analysis

<i>{datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        return self._send_message(message)
    
    def send_price_change_alert(
        self,
        symbol: str,
        old_price: float,
        new_price: float,
        change_pct: float,
        timeframe: str = "5min"
    ) -> bool:
        """
        Send price change alert
        
        Args:
            symbol: Trading symbol
            old_price: Previous price
            new_price: New price
            change_pct: Change percentage
            timeframe: Timeframe of change
            
        Returns:
            True if successful
        """
        
        # Direction emoji
        if change_pct > 0:
            direction = "📈 BULLISH MOVE"
            emoji = "🟢"
        else:
            direction = "📉 BEARISH MOVE"
            emoji = "🔴"
        
        change_pips = (new_price - old_price) * 10000
        
        message = f"""
{emoji} <b>PRICE ALERT - {symbol}</b>

<b>{direction}</b>

<b>Previous:</b> {old_price:.2f}
<b>Current:</b> {new_price:.2f}
<b>Change:</b> {change_pct:+.2f}% ({change_pips:+.0f} pips)
<b>Timeframe:</b> {timeframe}

⚠️ Significant price movement detected!
Check charts for potential opportunities.

<i>{datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        return self._send_message(message)
    
    def send_custom_message(self, title: str, body: str) -> bool:
        """
        Send custom formatted message
        
        Args:
            title: Message title
            body: Message body
            
        Returns:
            True if successful
        """
        message = f"""
<b>{title}</b>

{body}

<i>{datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")} UTC</i>
"""
        return self._send_message(message)
