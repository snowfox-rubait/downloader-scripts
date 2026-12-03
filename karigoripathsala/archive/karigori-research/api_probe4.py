#!/usr/bin/env python3
"""Fourth-stage probe: follow chunk imports from the lesson chunk
and report sanitized fetch/API contexts."""
from __future__ import annotations

import re
from urllib.parse import urljoin

import requests

BASE = "https://www.karigoripathsala.com/_nuxt/"
START = ["BQpgoL3P.js", "CGZcNgln.js"]


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:220]


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    seen: set[str] = set()
    queue = list(START)
    while queue and len(seen) < 12:
        name = queue.pop(0)
        if name in seen:
            continue
        seen.add(name)
        body = s.get(urljoin(BASE, name), timeout=60).text
        imports = re.findall(r'from"\./([A-Za-z0-9_\-]+\.js)"', body) + \
            re.findall(r'import"\./([A-Za-z0-9_\-]+\.js)"', body)
        print(f"=== {name} bytes={len(body)} imports={imports}")
        for term in ("$fetch", "useFetch", "/api", "api/", "my-courses", "contents",
                     "video.source", "Authorization", "Bearer", "credentials", "headers"):
            hits = [m.start() for m in re.finditer(re.escape(term), body)]
            if hits:
                print(f"  term {term}: {len(hits)} hits")
                for pos in hits[:5]:
                    print(f"    ...{sanitize(body[max(0, pos-80):pos+130])}...")
        for imp in imports:
            if imp not in seen:
                queue.append(imp)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
