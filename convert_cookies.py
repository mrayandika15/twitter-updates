"""Convert browser-exported cookies (JSON) to twikit-compatible format.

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
