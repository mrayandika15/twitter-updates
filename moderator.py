from __future__ import annotations

import asyncio
import json
import logging
import re

logger = logging.getLogger("twitter-updates.moderator")

SYSTEM_PROMPT = (
    "You are a tweet analyst. You MUST respond with ONLY a valid JSON object, "
    "no markdown, no code fences, no explanation. Just the raw JSON."
)

TWEET_TEMPLATE = """Analyze this tweet:

Author: @{author} ({author_name})
Tweet: {text}
Posted: {created_at}
Engagement: {likes} likes, {retweets} retweets

Return a JSON object with these fields:
- "is_relevant" (bool): true if this is an update, announcement, product launch, technical insight, or news. false for casual banter, memes, jokes, or personal opinions without substance.
- "summary" (string): 1-2 sentence summary.
- "importance" (string): "high", "medium", or "low".
- "category" (string): one of "announcement", "product", "technical", "opinion", "thread", "news", "other"."""


def _extract_json(text: str) -> dict:
    """Extract JSON object from text that may contain markdown or prose."""
    # Try direct parse first
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Strip code fences
    cleaned = re.sub(r"```(?:json)?\s*", "", text)
    cleaned = cleaned.strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Find first { ... } block
    match = re.search(r"\{[^{}]*\}", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group())
        except json.JSONDecodeError:
            pass

    raise json.JSONDecodeError("No valid JSON found in output", text, 0)


async def moderate_tweet(tweet: dict, model: str = "sonnet") -> dict | None:
    """Pass a tweet through Claude CLI for analysis.
    Returns enriched tweet dict if relevant, None if not.
    """
    user_msg = TWEET_TEMPLATE.format(
        author=tweet["author"],
        author_name=tweet.get("author_name", ""),
        text=tweet["text"],
        created_at=tweet.get("created_at", ""),
        likes=tweet.get("metrics", {}).get("likes", 0),
        retweets=tweet.get("metrics", {}).get("retweets", 0),
    )

    try:
        process = await asyncio.create_subprocess_exec(
            "claude",
            "-p", user_msg,
            "--model", model,
            "--output-format", "json",
            "--append-system-prompt", SYSTEM_PROMPT,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await asyncio.wait_for(
            process.communicate(), timeout=60
        )

        if process.returncode != 0:
            logger.warning(
                f"Claude CLI failed for tweet {tweet['id']}: {stderr.decode()[:200]}"
            )
            return _fallback(tweet)

        # --output-format json wraps response in {"type":"result","result":"..."}
        envelope = json.loads(stdout.decode())
        raw_result = envelope.get("result", "")
        analysis = _extract_json(raw_result)

        if not analysis.get("is_relevant", False):
            logger.debug(f"Tweet {tweet['id']} filtered as not relevant")
            return None

        return {
            **tweet,
            "summary": analysis.get("summary", tweet["text"][:100]),
            "importance": analysis.get("importance", "low"),
            "category": analysis.get("category", "other"),
        }

    except asyncio.TimeoutError:
        logger.warning(f"Claude CLI timed out for tweet {tweet['id']}")
        return _fallback(tweet)
    except json.JSONDecodeError as e:
        logger.warning(f"Failed to parse Claude output for tweet {tweet['id']}: {e}")
        return _fallback(tweet)
    except Exception as e:
        logger.error(f"Moderation error for tweet {tweet['id']}: {e}")
        return _fallback(tweet)


def _fallback(tweet: dict) -> dict:
    """Fallback: include tweet with raw text when Claude fails."""
    return {
        **tweet,
        "summary": tweet["text"][:200],
        "importance": "low",
        "category": "other",
    }


async def moderate_tweets(tweets: list[dict], model: str = "sonnet") -> list[dict]:
    """Process all tweets through Claude sequentially.
    Returns filtered list sorted by importance.
    """
    importance_order = {"high": 0, "medium": 1, "low": 2}
    results = []

    for i, tweet in enumerate(tweets):
        logger.info(f"Moderating tweet {i+1}/{len(tweets)} from @{tweet['author']}")
        result = await moderate_tweet(tweet, model)
        if result is not None:
            results.append(result)

    results.sort(key=lambda t: importance_order.get(t.get("importance", "low"), 2))
    logger.info(f"Moderation: {len(results)}/{len(tweets)} tweets passed filter")
    return results
