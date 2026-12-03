#!/usr/bin/env python3
"""Diagnose Karigori API auth responses without printing credentials."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from authentication import API_BASE, build_session, extract_token

PATHS = [
    "my-course",
    "content/odhzay-prthmpart-2dwiteey",
    "courses/4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh",
]


def summarize(resp) -> str:
    ctype = resp.headers.get("content-type", "")
    try:
        data = resp.json()
    except ValueError:
        text = re.sub(r"\s+", " ", resp.text[:200]).strip()
        return f"status={resp.status_code} type={ctype} text={text!r}"
    if isinstance(data, dict):
        keys = sorted(data.keys())[:20]
        msg = data.get("message") or data.get("error") or data.get("status")
        return f"status={resp.status_code} type={ctype} keys={keys} message={msg!r}"
    if isinstance(data, list):
        return f"status={resp.status_code} type={ctype} list_len={len(data)}"
    return f"status={resp.status_code} type={ctype} json_type={type(data).__name__}"


def main() -> int:
    cookies = sys.argv[1] if len(sys.argv) > 1 else "cookies.txt"
    session = build_session(cookies)
    token = extract_token(session.cookies)
    print(f"token_present={bool(token)}")
    if token:
        print(f"token_segments={token.count('.') + 1} token_len_bucket={'long' if len(token) > 100 else 'short'}")
    for path in PATHS:
        resp = session.get(API_BASE + path, timeout=30)
        print(f"GET {path}: {summarize(resp)}")
    if token:
        headers = {"Accept": "application/json", "Authorization": f"Bearer {token}"}
        resp = session.get(API_BASE + "my-course", headers=headers, timeout=30)
        print(f"GET my-course explicit-header: {summarize(resp)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
