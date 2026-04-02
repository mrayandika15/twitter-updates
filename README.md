# Twitter Updates Bot

A Python bot that monitors Twitter/X for new tweets, summarizes and filters them using local Claude CLI, and sends daily notifications to Telegram.

## How It Works

```mermaid
flowchart LR
    A["Twitter/X"] -->|twikit| B["Fetch Tweets"]
    B -->|Home Timeline\n+ Watchlist| C["Claude CLI\n(Sonnet)"]
    C -->|Summarize\n& Filter| D{"Relevant?"}
    D -->|Yes| E["Telegram\nNotification"]
    D -->|No| F["Skipped"]
    G["state.json"] <-->|Track last\nseen IDs| B
    H["accounts.txt"] -->|Must-watch\naccounts| B
```

1. **Fetches tweets** from your home timeline + must-watch accounts via [twikit](https://github.com/d60/twikit)
2. **Moderates with Claude** - each tweet is analyzed by Claude Sonnet (local CLI) to determine relevance, summarize content, and rate importance
3. **Sends to Telegram** - filtered updates are formatted and sent to your Telegram chat/channel
4. **Tracks state** - remembers last seen tweet IDs to avoid duplicate notifications

## Features

- **Two tweet sources**: Home timeline (all followed accounts) + specific must-watch accounts
- **AI-powered filtering**: Claude skips casual banter, memes, and noise - only sends actual updates, announcements, and insights
- **Importance ranking**: Tweets tagged as HIGH / MEDIUM / LOW priority
- **Category tagging**: announcement, product, technical, opinion, thread, news
- **Deduplication**: Tweets appearing in both sources are merged
- **Configurable**: Easy to add/remove monitored accounts

## Prerequisites

- Python 3.10+
- [Claude CLI](https://docs.anthropic.com/en/docs/claude-code) installed and authenticated
- A Telegram bot token (from [@BotFather](https://t.me/BotFather))
- A Twitter/X account

## Setup

### 1. Clone and install

```bash
git clone https://github.com/mrayandika15/twitter-updates.git
cd twitter-updates
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

> **Note:** twikit 2.3.3 has a known Cloudflare issue. Install the patched fork:
> ```bash
> pip install --force-reinstall --no-deps git+https://github.com/ryanstoic/twikit.git@fix/ondemand-regex-webpack-format
> ```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your credentials:

```env
TWITTER_USERNAME=your_twitter_username
TWITTER_EMAIL=your_email
TWITTER_PASSWORD=your_password
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
CLAUDE_MODEL=sonnet
FETCH_HOME_TIMELINE=true
ACCOUNTS_FILE=accounts.txt
```

### 3. Set up Twitter cookies

Twikit requires browser cookies to bypass Cloudflare. Direct login is blocked.

1. Log into https://x.com in your browser
2. Open DevTools (F12) > **Application** tab > **Cookies** > `https://x.com`
3. Open DevTools **Console** and run:
   ```javascript
   cookieStore.getAll().then(cookies => {
     const result = cookies.reduce((obj, c) => { obj[c.name] = c.value; return obj; }, {});
     console.log(JSON.stringify(result));
   });
   ```
4. Copy the output to `data/cookies.json`
5. **Important**: Also find the `auth_token` cookie in the Application tab (it's HttpOnly, not exported by JS) and add it manually to the JSON

### 4. Set up Telegram bot

1. Message [@BotFather](https://t.me/BotFather) on Telegram, send `/newbot`
2. Copy the bot token to `.env` as `TELEGRAM_BOT_TOKEN`
3. Send `/start` to your new bot, then get your chat ID:
   ```bash
   curl -s "https://api.telegram.org/bot<TOKEN>/getUpdates" | python3 -m json.tool
   ```
4. Copy the `chat.id` value to `.env` as `TELEGRAM_CHAT_ID`

### 5. Configure monitored accounts

Edit `accounts.txt` (one Twitter handle per line):

```
sama
VitalikButerin
elikikosk
```

## Usage

### Manual run

```bash
python main.py
```

### Daily cron job (9 AM)

```bash
crontab -e
```

Add:

```
0 9 * * * cd /path/to/twitter-updates && .venv/bin/python main.py >> data/cron.log 2>&1
```

## Project Structure

```
twitter-updates/
├── main.py              # Entry point - orchestrates the pipeline
├── twitter_client.py    # Twitter fetching via twikit (home + accounts)
├── moderator.py         # Claude CLI content analysis and filtering
├── notifier.py          # Telegram message formatting and sending
├── state.py             # Last seen tweet ID persistence
├── accounts.txt         # Must-watch accounts list
├── setup_cookies.py     # Interactive cookie setup helper
├── convert_cookies.py   # Browser cookie format converter
├── .env.example         # Environment variables template
└── data/                # Runtime data (gitignored)
    ├── cookies.json     # Twitter session cookies
    ├── state.json       # Last seen tweet IDs
    └── bot.log          # Application logs
```

## How Moderation Works

Each tweet is sent to Claude Sonnet via the CLI with a prompt that asks it to:

- **Filter**: Is this an actual update/announcement or just casual banter?
- **Summarize**: 1-2 sentence summary of the content
- **Rate importance**: high / medium / low
- **Categorize**: announcement, product, technical, opinion, thread, news, other

Only tweets marked as relevant are sent to Telegram. If Claude is unavailable, tweets are included with raw text as a fallback.

## Example Telegram Output

```
Twitter Updates - 02 Apr 2026

[HIGH] @sama - announcement
OpenAI announces new partnership with major cloud provider for enterprise AI deployment.
View tweet: https://x.com/sama/status/123456

[MEDIUM] @VitalikButerin - technical
Vitalik shares analysis of Ethereum's latest protocol upgrade and its impact on gas fees.
View tweet: https://x.com/VitalikButerin/status/789012
```

## License

MIT
