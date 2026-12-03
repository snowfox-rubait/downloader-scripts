#!/usr/bin/env python3
"""Probe profile/my-course route chunks for enrolled-course endpoints."""
from __future__ import annotations

import re
from urllib.parse import urljoin

import requests

BASE = "https://www.karigoripathsala.com"
LESSON_URL = (BASE + "/my-courses/4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh/"
              "odhzay-prthmpart-2dwiteey")


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:240]


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    resp = s.get(LESSON_URL, timeout=30)
    scripts = re.findall(r'<script[^>]+src="([^"]+)"', resp.text)
    main_url = next(urljoin(resp.url, src) for src in scripts if "/_nuxt/" in src)
    main = s.get(main_url, timeout=60).text
    chunks = set()
    for term in ("profile-index-my-course", "my-course", "my-courses"):
        for m in re.finditer(re.escape(term), main):
            window = main[max(0, m.start() - 200):m.start() + 700]
            print(f"main {term}: ...{sanitize(window)}...")
            cm = re.search(r'import\("\./([A-Za-z0-9_\-]+\.js)"\)', window)
            if cm:
                chunks.add(cm.group(1))
    print(f"chunks: {sorted(chunks)}")
    for name in sorted(chunks):
        body = s.get(urljoin(main_url, name), timeout=60).text
        print(f"=== {name} bytes={len(body)}")
        templates = sorted({m.group(1) for m in re.finditer(r"`([^`]{2,140})`", body)
                            if re.search(r"course|profile|enroll|subscription|my-", m.group(1), re.I)})
        for t in templates:
            print(f"  tpl: {sanitize(t)}")
        lits = sorted({m.group(1) for m in re.finditer(r"""["']([A-Za-z0-9_\-./${}]{3,140})["']""", body)
                       if re.search(r"course|profile|enroll|subscription|my-", m.group(1), re.I)})
        for lit in lits[:80]:
            print(f"  lit: {sanitize(lit)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
