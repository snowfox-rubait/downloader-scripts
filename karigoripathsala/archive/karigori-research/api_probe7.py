#!/usr/bin/env python3
"""Seventh-stage probe: token storage key names + outline endpoints."""
from __future__ import annotations

import re
from urllib.parse import urljoin

import requests

BASE = "https://www.karigoripathsala.com/_nuxt/"


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:260]


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    auth = s.get(urljoin(BASE, "C9M0EKav.js"), timeout=60).text
    print("=== auth store C9M0EKav.js")
    for term in ("localStorage", "sessionStorage", "cookie", "persist", "token", "setTokenUser"):
        hits = [m.start() for m in re.finditer(re.escape(term), auth)]
        print(f"  term {term}: {len(hits)} hits")
        for pos in hits[:4]:
            print(f"    ...{sanitize(auth[max(0, pos-90):pos+140])}...")
    main = s.get(urljoin(BASE, "BMLwitc1.js"), timeout=60).text
    print("=== main bundle templates with course/content/section")
    templates = sorted({m.group(1) for m in re.finditer(r"`([^`]{2,140})`", main)
                        if re.search(r"course|content|section", m.group(1), re.I)})
    for t in templates:
        print(f"  tpl: {sanitize(t)}")
    lits = sorted({m.group(1) for m in re.finditer(r"""["']([A-Za-z0-9_\-./${}]{3,140})["']""", main)
                   if re.search(r"^(my-)?courses?/|contents?/|sections?/", m.group(1))})
    for lit in lits:
        print(f"  lit: {sanitize(lit)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
