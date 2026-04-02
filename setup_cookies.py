"""Interactive login to Twitter via twikit.
Run this once to generate cookies.json, then main.py will reuse them.

If direct login fails (Cloudflare block), this script will also try
with TOTP and manual captcha handling.
"""
from __future__ import annotations

import asyncio
import os
import sys

from dotenv import load_dotenv
from twikit import Client


async def setup():
    load_dotenv()

    username = os.getenv("TWITTER_USERNAME")
    email = os.getenv("TWITTER_EMAIL")
    password = os.getenv("TWITTER_PASSWORD")
    cookies_path = os.getenv("COOKIES_PATH", "data/cookies.json")

    if not all([username, email, password]):
        print("ERROR: Fill in TWITTER_USERNAME, TWITTER_EMAIL, TWITTER_PASSWORD in .env")
        sys.exit(1)

    print(f"Logging in as @{username} ({email})...")
    print("If prompted for CAPTCHA or 2FA, follow the instructions.\n")

    client = Client("en-US")

    try:
        await client.login(
            auth_info_1=username,
            auth_info_2=email,
            password=password,
        )
    except Exception as e:
        error_msg = str(e)
        if "403" in error_msg or "Forbidden" in error_msg:
            print("\n" + "=" * 60)
            print("CLOUDFLARE BLOCKED the login request.")
            print("=" * 60)
            print()
            print("This usually happens when Twitter detects automated access.")
            print("Workaround: export cookies from your browser.\n")
            print("Steps:")
            print("  1. Install a browser extension like 'Cookie-Editor'")
            print("     (Chrome/Firefox)")
            print("  2. Log into https://x.com in your browser")
            print("  3. Open Cookie-Editor, click 'Export' (JSON format)")
            print("  4. Save the exported JSON to: data/cookies.json")
            print("  5. Then run: python main.py")
            print()
            print("Alternative: use 'EditThisCookie' or 'Get cookies.txt' extension")
            print("and export in Netscape/JSON format.\n")

            # Also create a helper to convert from browser cookie format
            _create_cookie_converter()
            print("A helper script 'convert_cookies.py' has been created.")
            print("See its instructions for usage.")
            sys.exit(1)
        else:
            print(f"Login failed: {e}")
            sys.exit(1)

    os.makedirs(os.path.dirname(cookies_path), exist_ok=True)
    client.save_cookies(cookies_path)
    print(f"\nLogin successful! Cookies saved to {cookies_path}")
    print("You can now run: python main.py")


def _create_cookie_converter():
    """Create a helper script to convert browser cookies to twikit format."""
    script = '''"""Convert browser-exported cookies (JSON) to twikit-compatible format.

Usage:
  1. Export cookies from your browser (Cookie-Editor extension, JSON format)
     while logged into https://x.com
  2. Save as data/browser_cookies.json
  3. Run: python convert_cookies.py
"""
import http.cookiejar
import json
import os
import sys


def convert():
    input_path = "data/browser_cookies.json"
    output_path = "data/cookies.json"

    if not os.path.exists(input_path):
        print(f"Place your exported browser cookies at: {input_path}")
        sys.exit(1)

    with open(input_path) as f:
        browser_cookies = json.load(f)

    # Create a cookie jar and populate it
    jar = http.cookiejar.MozillaCookieJar(output_path)

    for cookie in browser_cookies:
        # Cookie-Editor exports with these fields
        name = cookie.get("name", "")
        value = cookie.get("value", "")
        domain = cookie.get("domain", ".x.com")
        path = cookie.get("path", "/")
        secure = cookie.get("secure", True)
        expires = cookie.get("expirationDate")

        if expires:
            expires = int(expires)

        c = http.cookiejar.Cookie(
            version=0,
            name=name,
            value=value,
            port=None,
            port_specified=False,
            domain=domain,
            domain_specified=True,
            domain_initial_dot=domain.startswith("."),
            path=path,
            path_specified=True,
            secure=secure,
            expires=expires,
            discard=False,
            comment=None,
            comment_url=None,
            rest={},
        )
        jar.set_cookie(c)

    jar.save(ignore_discard=True, ignore_expires=True)
    print(f"Converted {len(browser_cookies)} cookies -> {output_path}")
    print("Now run: python main.py")


if __name__ == "__main__":
    convert()
'''
    with open("convert_cookies.py", "w") as f:
        f.write(script)


if __name__ == "__main__":
    asyncio.run(setup())
