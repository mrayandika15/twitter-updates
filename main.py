import asyncio
import logging
import os
import sys

from dotenv import load_dotenv

from moderator import moderate_tweets
from notifier import send_updates
from state import load_state, save_state
from twitter_client import create_client, fetch_all, load_accounts

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/bot.log", mode="a"),
    ],
)
logger = logging.getLogger("twitter-updates")


def validate_env() -> dict:
    """Validate required environment variables and return config dict."""
    required = ["TWITTER_USERNAME", "TWITTER_EMAIL", "TWITTER_PASSWORD",
                "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        logger.error(f"Missing required env vars: {', '.join(missing)}")
        logger.error("Copy .env.example to .env and fill in your credentials")
        sys.exit(1)

    return {
        "twitter_username": os.getenv("TWITTER_USERNAME"),
        "twitter_email": os.getenv("TWITTER_EMAIL"),
        "twitter_password": os.getenv("TWITTER_PASSWORD"),
        "telegram_token": os.getenv("TELEGRAM_BOT_TOKEN"),
        "telegram_chat_id": os.getenv("TELEGRAM_CHAT_ID"),
        "claude_model": os.getenv("CLAUDE_MODEL", "sonnet"),
        "fetch_home": os.getenv("FETCH_HOME_TIMELINE", "true").lower() == "true",
        "accounts_file": os.getenv("ACCOUNTS_FILE", "accounts.txt"),
        "cookies_path": os.getenv("COOKIES_PATH", "data/cookies.json"),
        "state_path": os.getenv("STATE_PATH", "data/state.json"),
    }


async def run():
    load_dotenv()
    config = validate_env()

    # Load must-watch accounts
    accounts = load_accounts(config["accounts_file"])
    logger.info(f"Must-watch accounts: {accounts}")
    logger.info(f"Home timeline: {'enabled' if config['fetch_home'] else 'disabled'}")

    # Load state
    state = load_state(config["state_path"])

    # Fetch tweets from both sources
    client = await create_client(
        username=config["twitter_username"],
        email=config["twitter_email"],
        password=config["twitter_password"],
        cookies_path=config["cookies_path"],
    )

    new_tweets, updated_state = await fetch_all(
        client, accounts, state, fetch_home=config["fetch_home"]
    )
    logger.info(f"Fetched {len(new_tweets)} new tweets total")

    if not new_tweets:
        logger.info("No new tweets found. Done.")
        save_state(config["state_path"], updated_state)
        return

    # Limit to 5 most recent tweets for moderation
    new_tweets = new_tweets[-5:]
    logger.info(f"Processing top {len(new_tweets)} tweets for moderation")

    # Moderate through Claude
    moderated = await moderate_tweets(new_tweets, model=config["claude_model"])
    logger.info(f"{len(moderated)} tweets passed moderation")

    # Send to Telegram
    await send_updates(
        token=config["telegram_token"],
        chat_id=config["telegram_chat_id"],
        tweets=moderated,
    )

    # Save state only after successful send
    save_state(config["state_path"], updated_state)
    logger.info("State saved. Done.")


def main():
    asyncio.run(run())


if __name__ == "__main__":
    main()
