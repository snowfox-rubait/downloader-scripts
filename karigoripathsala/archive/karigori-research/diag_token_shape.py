#!/usr/bin/env python3
"""Print non-sensitive shape flags for the Karigori token cookie."""
from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))

from authentication import API_BASE, build_session, extract_token


def summarize(resp) -> str:
    text = resp.text[:80].replace("\n", " ")
    return f"status={resp.status_code} text={text!r}"


def main() -> int:
    session = build_session(sys.argv[1] if len(sys.argv) > 1 else "cookies.txt")
    token = extract_token(session.cookies) or ""
    decoded = unquote(token)
    print(f"present={bool(token)}")
    print(f"has_pipe={('|' in token)} has_percent7c={('%7C' in token.upper())} "
          f"has_quote={token[:1] in chr(34) + chr(39)} has_space={(' ' in token)}")
    print(f"decoded_differs={decoded != token} decoded_has_pipe={('|' in decoded)}")
    variants = {
        "raw": token,
        "decoded": decoded,
        "unquoted": token.strip('"').strip("'"),
    }
    for name, value in variants.items():
        if not value:
            continue
        resp = session.get(
            API_BASE + "my-course",
            headers={"Accept": "application/json", "Authorization": f"Bearer {value}"},
            timeout=30,
        )
        print(f"variant {name}: {summarize(resp)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
