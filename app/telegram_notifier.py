"""
Telegram Notification Service
Sends trading signals to Telegram channel/group
"""

import logging
from typing import Optional
import asyncio
from telegram import Bot
from telegram.error import TelegramError
from telegram.constants import ParseMode

logger = logging.getLogger(__name__)


class TelegramNotifier:
    """Handles sending notifications to Telegram"""
    
    def __init__(self, bot_token: str, chat_id: str):
        """
        Initialize Telegram bot
        
        Args:
            bot_token: Telegram bot token
            chat_id: Chat ID or channel username (with @)
        """
        self.bot = Bot(token=bot_token)
        self.chat_id = chat_id
        logger.info(f"Telegram notifier initialized for chat: {chat_id}")
    
    async def send_message(self, message: str, parse_mode: str = ParseMode.MARKDOWN) -> bool:
        """
        Send message to Telegram
        
        Args:
            message: Message text to send
            parse_mode: Parse mode (Markdown, HTML, or None)
            
        Returns:
            True if sent successfully, False otherwise
        """
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                parse_mode=parse_mode
            )
            logger.info(f"Message sent to Telegram chat: {self.chat_id}")
            return True
            
        except TelegramError as e:
            logger.error(f"Telegram error: {e}")
            return False
        except Exception as e:
            logger.error(f"Error sending message: {e}", exc_info=True)
            return False
    
    async def send_signal(self, signal_message: str) -> bool:
        """
        Send trading signal to Telegram
        
        Args:
            signal_message: Formatted signal message
            
        Returns:
            True if sent successfully
        """
        return await self.send_message(signal_message)
    
    async def send_alert(self, alert_message: str) -> bool:
        """
        Send alert message to Telegram
        
        Args:
            alert_message: Alert message
            
        Returns:
            True if sent successfully
        """
        formatted_message = f"⚠️ **ALERT** ⚠️\n\n{alert_message}"
        return await self.send_message(formatted_message)
    
    async def send_error(self, error_message: str) -> bool:
        """
        Send error notification to Telegram
        
        Args:
            error_message: Error message
            
        Returns:
            True if sent successfully
        """
        formatted_message = f"🚨 **ERROR** 🚨\n\n{error_message}"
        return await self.send_message(formatted_message)
    
    async def test_connection(self) -> bool:
        """
        Test Telegram bot connection
        
        Returns:
            True if connection is working
        """
        try:
            bot_info = await self.bot.get_me()
            logger.info(f"Bot connected: @{bot_info.username}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to Telegram: {e}")
            return False
    
    def send_message_sync(self, message: str) -> bool:
        """
        Synchronous wrapper for send_message
        
        Args:
            message: Message to send
            
        Returns:
            True if sent successfully
        """
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            result = loop.run_until_complete(self.send_message(message))
            loop.close()
            return result
        except Exception as e:
            logger.error(f"Error in sync send: {e}")
            return False
