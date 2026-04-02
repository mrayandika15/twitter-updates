from __future__ import annotations

import logging
import os

from twikit import Client

logger = logging.getLogger("twitter-updates.twitter")


async def create_client(
    username: str, email: str, password: str, cookies_path: str
) -> Client:
    """Create and authenticate a twikit Client.
    Tries saved cookies first, falls back to fresh login.
    If login is blocked by Cloudflare, instructs user to run setup_cookies.py.
    """
    client = Client(
        "en-US",
        user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    )

    if os.path.exists(cookies_path):
        try:
            client.load_cookies(cookies_path)
            logger.info("Loaded saved cookies")
            return client
        except Exception as e:
            logger.warning(f"Cookie load failed ({e}), attempting fresh login")
            os.remove(cookies_path)

    try:
        await client.login(
            auth_info_1=username,
            auth_info_2=email,
            password=password,
        )
        os.makedirs(os.path.dirname(cookies_path), exist_ok=True)
        client.save_cookies(cookies_path)
        logger.info("Fresh login successful, cookies saved")
    except Exception as e:
        error_msg = str(e)
        if "403" in error_msg or "Forbidden" in error_msg or "blocked" in error_msg.lower():
            logger.error(
                "Twitter login blocked by Cloudflare. "
                "Run 'python setup_cookies.py' to login interactively first."
            )
        raise

    return client


def load_accounts(path: str) -> list[str]:
    """Read accounts.txt, return list of screen names.
    Skips empty lines and lines starting with #.
    """
    if not os.path.exists(path):
        return []
    with open(path, "r") as f:
        lines = f.readlines()
    return [
        line.strip().lstrip("@")
        for line in lines
        if line.strip() and not line.strip().startswith("#")
    ]


def _tweet_to_dict(tweet, source: str) -> dict:
    """Convert a twikit Tweet object to a plain dict."""
    author = tweet.user
    return {
        "id": tweet.id,
        "text": tweet.text or "",
        "author": author.screen_name if author else "unknown",
        "author_name": author.name if author else "unknown",
        "created_at": str(tweet.created_at) if tweet.created_at else "",
        "url": f"https://x.com/{author.screen_name}/status/{tweet.id}" if author else "",
        "metrics": {
            "likes": tweet.favorite_count or 0,
            "retweets": tweet.retweet_count or 0,
            "replies": tweet.reply_count or 0,
        },
        "source": source,
    }


async def fetch_home_timeline(client: Client, last_seen_id: str | None) -> list[dict]:
    """Fetch tweets from home timeline, filtering to only new ones."""
    try:
        timeline = await client.get_timeline(count=40)
        tweets = []
        for tweet in timeline:
            if last_seen_id and int(tweet.id) <= int(last_seen_id):
                continue
            tweets.append(_tweet_to_dict(tweet, source="home"))
        logger.info(f"Home timeline: {len(tweets)} new tweets")
        return tweets
    except Exception as e:
        logger.error(f"Failed to fetch home timeline: {e}")
        return []


async def fetch_account_tweets(
    client: Client,
    screen_name: str,
    last_seen_id: str | None,
    cached_user_id: str | None,
) -> tuple[list[dict], str | None]:
    """Fetch new tweets from a specific account.
    Returns (tweets, user_id) where user_id can be cached for next run.
    """
    try:
        if cached_user_id:
            user_id = cached_user_id
        else:
            user = await client.get_user_by_screen_name(screen_name)
            user_id = user.id

        result = await client.get_user_tweets(user_id, "Tweets", count=20)
        tweets = []
        for tweet in result:
            if last_seen_id and int(tweet.id) <= int(last_seen_id):
                continue
            tweets.append(_tweet_to_dict(tweet, source="watchlist"))

        logger.info(f"@{screen_name}: {len(tweets)} new tweets")
        return tweets, user_id

    except Exception as e:
        logger.error(f"Failed to fetch @{screen_name}: {e}")
        return [], cached_user_id


async def fetch_all(
    client: Client,
    accounts: list[str],
    state: dict,
    fetch_home: bool = True,
) -> tuple[list[dict], dict]:
    """Fetch from home timeline + must-watch accounts. Deduplicate by tweet ID.
    Returns (all_tweets, updated_state).
    """
    updated_state = dict(state)
    all_tweets = {}

    # Source 1: Home timeline
    if fetch_home:
        home_state = state.get("__home_timeline__", {})
        home_last_id = home_state.get("last_id")
        home_tweets = await fetch_home_timeline(client, home_last_id)
        for t in home_tweets:
            all_tweets[t["id"]] = t
        if home_tweets:
            max_id = max(home_tweets, key=lambda t: int(t["id"]))["id"]
            updated_state["__home_timeline__"] = {"last_id": max_id}

    # Source 2: Must-watch accounts
    for screen_name in accounts:
        acct_state = state.get(screen_name, {})
        last_id = acct_state.get("last_id")
        cached_uid = acct_state.get("user_id")

        tweets, user_id = await fetch_account_tweets(
            client, screen_name, last_id, cached_uid
        )

        for t in tweets:
            all_tweets[t["id"]] = t  # dedup by ID

        new_last_id = last_id
        if tweets:
            new_last_id = max(tweets, key=lambda t: int(t["id"]))["id"]

        updated_state[screen_name] = {
            "last_id": new_last_id or last_id,
            "user_id": user_id,
        }

    # Sort chronologically
    result = sorted(all_tweets.values(), key=lambda t: int(t["id"]))
    return result, updated_state
