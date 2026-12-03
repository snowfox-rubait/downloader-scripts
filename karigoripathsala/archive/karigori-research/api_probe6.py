#!/usr/bin/env python3
"""Sixth-stage probe: endpoint literals in lesson/course chunks."""
from __future__ import annotations

import re
from urllib.parse import urljoin

import requests

BASE = "https://www.karigoripathsala.com/_nuxt/"
CHUNKS = ["BQpgoL3P.js", "CGZcNgln.js", "C9M0EKav.js", "hJRONTqU.js"]


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:240]


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    for name in CHUNKS:
        body = s.get(urljoin(BASE, name), timeout=60).text
        print(f"=== {name}")
        templates = sorted({m.group(1) for m in re.finditer(r"`([^`]{2,120})`", body)
                            if "/" in m.group(1)})
        for t in templates:
            print(f"  tpl: {sanitize(t)}")
        lits = sorted({m.group(1) for m in re.finditer(
            r"""["']([A-Za-z0-9_\-./${}]{3,120})["']""", body)
            if re.search(r"course|content|section|lesson", m.group(1), re.I)})
        for lit in lits:
            print(f"  lit: {sanitize(lit)}")
        for m in re.finditer(r"method\s*:\s*[\"'](GET|POST|PUT|DELETE)[\"']", body):
            print(f"  method: {m.group(1)} at ...{sanitize(body[max(0, m.start()-120):m.start()+60])}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
