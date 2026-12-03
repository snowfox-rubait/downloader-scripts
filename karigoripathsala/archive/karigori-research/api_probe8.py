#!/usr/bin/env python3
"""Eighth-stage probe: token storage + login payload field names."""
from __future__ import annotations

import re
from urllib.parse import urljoin

import requests

BASE = "https://www.karigoripathsala.com/_nuxt/"


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:300]


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    client = s.get(urljoin(BASE, "hJRONTqU.js"), timeout=60).text
    print("=== api client chunk (sanitized, key names only)")
    print(sanitize(client))
    auth = s.get(urljoin(BASE, "C9M0EKav.js"), timeout=60).text
    print("=== auth actions contexts")
    for term in ("checkUser", "login-with-otp", "sendEmailOtp", "otp/verify", "verify"):
        for m in re.finditer(re.escape(term), auth):
            print(f"  {term}: ...{sanitize(auth[max(0, m.start()-60):m.start()+220])}...")
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
