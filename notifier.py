import logging
from datetime import datetime

from telegram import Bot
from telegram.constants import ParseMode

logger = logging.getLogger("twitter-updates.notifier")

# Characters that must be escaped in Telegram MarkdownV2
_MD_ESCAPE_CHARS = r"_*[]()~`>#+-=|{}.!"


def escape_md(text: str) -> str:
    """Escape special characters for Telegram MarkdownV2."""
    result = []
    for ch in text:
        if ch in _MD_ESCAPE_CHARS:
            result.append("\\")
        result.append(ch)
    return "".join(result)


def _importance_emoji(importance: str) -> str:
    if importance == "high":
        return "!!!"
    elif importance == "medium":
        return "!!"
    return "!"


def format_message(tweets: list[dict]) -> str:
    """Format moderated tweets into a Telegram MarkdownV2 message."""
    today = datetime.now().strftime("%d %b %Y")
    lines = [f"*Twitter Updates \\- {escape_md(today)}*", ""]

    for tweet in tweets:
        importance = tweet.get("importance", "low").upper()
        author = tweet.get("author", "unknown")
        category = tweet.get("category", "other")
        summary = tweet.get("summary", "")
        url = tweet.get("url", "")
        source_tag = tweet.get("source", "")

        lines.append(
            f"*\\[{escape_md(importance)}\\]* @{escape_md(author)} "
            f"\\- {escape_md(category)}"
        )
        lines.append(escape_md(summary))
        if url:
            lines.append(f"[View tweet]({url})")
        lines.append("")

    if not tweets:
        lines.append(escape_md("No notable updates today."))

    return "\n".join(lines)


def format_message_plain(tweets: list[dict]) -> str:
    """Format as plain text (fallback if MarkdownV2 fails)."""
    today = datetime.now().strftime("%d %b %Y")
    lines = [f"Twitter Updates - {today}", ""]

    for tweet in tweets:
        importance = tweet.get("importance", "low").upper()
        author = tweet.get("author", "unknown")
        category = tweet.get("category", "other")
        summary = tweet.get("summary", "")
        url = tweet.get("url", "")

        lines.append(f"[{importance}] @{author} - {category}")
        lines.append(summary)
        if url:
            lines.append(url)
        lines.append("")

    if not tweets:
        lines.append("No notable updates today.")

    return "\n".join(lines)


async def send_notification(token: str, chat_id: str, message: str) -> None:
    """Send a message to Telegram. Splits if >4096 chars."""
    bot = Bot(token=token)
    max_len = 4096

    # Try MarkdownV2 first, fall back to plain text
    try:
        if len(message) <= max_len:
            await bot.send_message(
                chat_id=chat_id, text=message, parse_mode=ParseMode.MARKDOWN_V2
            )
        else:
            # Split on double newlines to keep messages coherent
            chunks = _split_message(message, max_len)
            for chunk in chunks:
                await bot.send_message(
                    chat_id=chat_id, text=chunk, parse_mode=ParseMode.MARKDOWN_V2
                )
        logger.info("Telegram notification sent (MarkdownV2)")
    except Exception as e:
        logger.warning(f"MarkdownV2 send failed ({e}), retrying as plain text")
        # Caller should handle providing plain text fallback
        raise


async def send_updates(token: str, chat_id: str, tweets: list[dict]) -> None:
    """High-level: format and send tweet updates to Telegram."""
    if not tweets:
        logger.info("No tweets to send, skipping notification")
        return

    message = format_message(tweets)
    try:
        await send_notification(token, chat_id, message)
    except Exception:
        # Fallback to plain text
        plain = format_message_plain(tweets)
        bot = Bot(token=token)
        if len(plain) <= 4096:
            await bot.send_message(chat_id=chat_id, text=plain)
        else:
            for chunk in _split_message(plain, 4096):
                await bot.send_message(chat_id=chat_id, text=chunk)
        logger.info("Telegram notification sent (plain text fallback)")


def _split_message(text: str, max_len: int) -> list[str]:
    """Split a long message on paragraph boundaries."""
    chunks = []
    current = ""
    for paragraph in text.split("\n\n"):
        if len(current) + len(paragraph) + 2 > max_len:
            if current:
                chunks.append(current.strip())
            current = paragraph
        else:
            current += "\n\n" + paragraph if current else paragraph
    if current:
        chunks.append(current.strip())
    return chunks
