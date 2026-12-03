#!/usr/bin/env python3
"""Third-stage probe: fetch Nuxt route chunks for my-courses pages
and report sanitized API path patterns and field-name contexts."""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

import requests

BASE = "https://www.karigoripathsala.com"
MAIN = BASE + "/_nuxt/BMLwitc1.js"


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:200]


def scan(name: str, body: str) -> None:
    print(f"=== {name} bytes={len(body)}")
    paths = sorted({m.group(1) for m in re.finditer(
        r"""["'`](/(?:api|v\d)/[A-Za-z0-9/_\-{}.$]+)["'`]""", body)})
    for p in paths:
        print(f"  path: {p}")
    for term in ("$fetch", "useFetch", "my-course", "contentslug", "video", "youtube",
                 "content_type", "type", "sections", "Authorization", "Bearer", "credentials"):
        hits = [m.start() for m in re.finditer(re.escape(term), body)]
        if hits:
            print(f"  term {term}: {len(hits)} hits")
            for pos in hits[:4]:
                print(f"    ...{sanitize(body[max(0, pos-70):pos+110])}...")


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    main = s.get(MAIN, timeout=60).text
    # Route chunk filenames for my-courses pages
    chunks = set()
    for m in re.finditer(r'my-courses-myCourseSlug[^\"]*\"[^\}]{0,400}?import\("\./([A-Za-z0-9_\-]+\.js)"\)', main):
        chunks.add(m.group(1))
    for m in re.finditer(r'import\("\./([A-Za-z0-9_\-]+\.js)"\)', main):
        pass
    print(f"route_chunks: {sorted(chunks)}")
    # Also grab the contentslug component chunk via wider window
    idx = main.find("my-courses-myCourseSlug-index-contentslug")
    if idx >= 0:
        window = main[idx:idx+600]
        m = re.search(r'import\("\./([A-Za-z0-9_\-]+\.js)"\)', window)
        if m:
            chunks.add(m.group(1))
            print(f"contentslug_chunk: {m.group(1)}")
    for chunk in sorted(chunks):
        url = urljoin(MAIN, chunk)
        body = s.get(url, timeout=60).text
        scan(chunk, body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
