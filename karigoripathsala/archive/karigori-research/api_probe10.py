#!/usr/bin/env python3
"""Tenth-stage probe: scan Nuxt chunks (import-pattern) for course
API literals."""
from __future__ import annotations

import re
from urllib.parse import urljoin

import requests

BASE = "https://www.karigoripathsala.com/_nuxt/"


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:220]


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    main = s.get(urljoin(BASE, "BMLwitc1.js"), timeout=60).text
    chunks = sorted(set(re.findall(r'import\("\./([A-Za-z0-9_\-]+\.js)"\)', main)))
    print(f"chunks_referenced: {len(chunks)}")
    hits = set()
    for name in chunks:
        try:
            body = s.get(urljoin(BASE, name), timeout=30).text
        except requests.RequestException:
            continue
        for m in re.finditer(r"`([^`]{2,140})`", body):
            t = m.group(1)
            if re.search(r"course|content|section", t, re.I) and "/" in t:
                hits.add((name, t))
        for m in re.finditer(r"""["']([A-Za-z0-9_\-./${}]{3,140})["']""", body):
            lit = m.group(1)
            if re.match(r"(my-)?courses?/|contents?/|sections?/|course/", lit):
                hits.add((name, lit))
    for name, hit in sorted(hits):
        print(f"  {name}: {sanitize(hit)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
