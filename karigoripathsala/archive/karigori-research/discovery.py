#!/usr/bin/env python3
"""CLI: inspect one Karigori Pathsala lesson or course URL.

Usage:
  KARIGORI_COOKIES=cookies.txt python3 discovery.py <lesson-url>
  python3 discovery.py --cookies cookies.txt <lesson-url>
  python3 discovery.py --cookies cookies.txt --course <course-url>

Prints sanitized JSON. Cookie values are never printed.
"""
from __future__ import annotations

import argparse
import json
import sys

from authentication import SessionExpired, build_session, fetch
from playlist import build_playlist
from video_extractor import extract_lesson


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--cookies", help="Netscape cookies file from a logged-in browser")
    parser.add_argument("--course", action="store_true", help="Treat URL as a course and build a playlist")
    args = parser.parse_args()

    session = build_session(args.cookies)
    try:
        resp = fetch(session, args.url)
    except SessionExpired as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.course:
        def fetch_html(url: str) -> str:
            return fetch(session, url).text

        try:
            playlist = build_playlist(args.url, resp.text, fetch_html)
        except SessionExpired as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(playlist, ensure_ascii=False, indent=2))
        return 0

    result = extract_lesson(resp.text, args.url)
    if not result:
        print("error: no video ID found; item may not be a video lesson "
              "or the page payload shape changed", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
