#!/usr/bin/env python3
"""Eleventh-stage probe: unauthenticated course endpoint shape."""
from __future__ import annotations

import requests

API = "https://api.karigoripathsala.com/api/"
SLUG = "4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh"


def shape(obj, depth=0, path=""):
    if depth > 3:
        return
    if isinstance(obj, dict):
        for k, v in list(obj.items())[:25]:
            print(f"{'  ' * depth}{path}{k}: {type(v).__name__}")
            shape(v, depth + 1, "")
    elif isinstance(obj, list) and obj:
        print(f"{'  ' * depth}[0]: {type(obj[0]).__name__} (len={len(obj)})")
        shape(obj[0], depth + 1, "")


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1", "Accept": "application/json"})
    for path in (f"courses/{SLUG}", f"my-courses/{SLUG}"):
        r = s.get(API + path, timeout=30)
        print(f"GET {path} -> {r.status_code} {r.headers.get('content-type')}")
        try:
            shape(r.json())
        except ValueError:
            print(f"  body[:160]: {r.text[:160]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
