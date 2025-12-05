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

    def __init__(self, bot_token: str, chat_id: str, startup_chat_id: Optional[str] = None):
        """
        Initialize Telegram bot

        Args:
            bot_token: Telegram bot token
            chat_id: Chat ID or channel username (with @) for signals
            startup_chat_id: Optional separate chat ID for startup/deploy notifications
        """
        self.bot = Bot(token=bot_token)
        self.chat_id = chat_id
        self.startup_chat_id = startup_chat_id
        logger.info(f"Telegram notifier initialized for chat: {chat_id} " f"(startup_chat_id={startup_chat_id})")

    async def send_message(
        self,
        message: str,
        parse_mode: str = ParseMode.MARKDOWN,
        chat_id: Optional[str] = None,
    ) -> bool:
        """
        Send message to Telegram

        Args:
            message: Message text to send
            parse_mode: Parse mode (Markdown, HTML, or None)
            chat_id: Optional override target chat (otherwise uses self.chat_id)

        Returns:
            True if sent successfully, False otherwise
        """
        target_chat = chat_id or self.chat_id

        try:
            msg = await self.bot.send_message(chat_id=target_chat, text=message, parse_mode=parse_mode)
            logger.info(f"Message sent to Telegram chat: {target_chat} (message_id={getattr(msg, 'message_id', None)})")
            # return the message object id for persistence
            return getattr(msg, "message_id", None)

        except TelegramError as e:
            logger.error(f"Telegram error: {e}")
            return None
        except Exception as e:
            logger.error(f"Error sending message: {e}", exc_info=True)
            return None

    async def send_signal(self, signal: dict) -> bool:
        """
        Send trading signal to Telegram (main signals channel)
        """
        emoji = "🟢" if signal['type'] == 'BUY' else "🔴"
        message = (
            f"{emoji} **{signal['type']} SIGNAL**\n"
            f"Symbol: `{signal['symbol']}`\n"
            f"Strategy: `{signal['strategy']}`\n"
            f"Price: `{signal['price']:.2f}`\n"
            f"SL: `{signal['stop_loss']:.2f}`\n"
            f"TP: `{signal['take_profit']:.2f}`\n"
            f"Reason: {signal['reason']}\n"
            f"Time: `{asyncio.get_event_loop().time()}`"
        )
        return await self.send_message(message)

    async def send_alert(self, alert_message: str) -> bool:
        """
        Send alert message to Telegram (signals channel)
        """
        formatted_message = f"⚠️ **ALERT** ⚠️\n\n{alert_message}"
        return await self.send_message(formatted_message)

    async def send_error(self, error_message: str) -> bool:
        """
        Send error notification to Telegram (signals channel)
        """
        formatted_message = f"🚨 **ERROR** 🚨\n\n{error_message}"
        return await self.send_message(formatted_message)

    async def send_startup(self, startup_message: str) -> Optional[int]:
        """
        Send startup/deploy notification.
        If startup_chat_id is set → send there, otherwise fallback to main chat_id.
        """
        target = self.startup_chat_id or self.chat_id
        return await self.send_message(startup_message, chat_id=target)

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
            logger.error(f"Error in sync send: {e}", exc_info=True)
            return False
