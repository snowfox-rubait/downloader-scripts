#!/usr/bin/env python3
"""Scan likely profile/my-course chunks for enrolled-course endpoints."""
from __future__ import annotations

import re
from urllib.parse import urljoin

import requests

BASE = "https://www.karigoripathsala.com/_nuxt/"
CHUNKS = ["Bsq79RWQ.js", "CkcQlBb0.js", "BkDadNOF.js"]


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:260]


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    for name in CHUNKS:
        body = s.get(urljoin(BASE, name), timeout=60).text
        print(f"=== {name} bytes={len(body)}")
        templates = sorted({m.group(1) for m in re.finditer(r"`([^`]{2,160})`", body)})
        for t in templates:
            print(f"  tpl: {sanitize(t)}")
        lits = sorted({m.group(1) for m in re.finditer(r"""["']([A-Za-z0-9_\-./${}]{3,160})["']""", body)
                       if re.search(r"course|profile|enroll|subscription|my-|order|user", m.group(1), re.I)})
        for lit in lits[:120]:
            print(f"  lit: {sanitize(lit)}")
        for term in ("$fetch", "useFetch", ".get(", ".post(", "api", "courses", "my-course"):
            hits = [m.start() for m in re.finditer(re.escape(term), body)]
            if hits:
                print(f"  term {term}: {len(hits)} hits")
                for pos in hits[:5]:
                    print(f"    ...{sanitize(body[max(0, pos-90):pos+150])}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
