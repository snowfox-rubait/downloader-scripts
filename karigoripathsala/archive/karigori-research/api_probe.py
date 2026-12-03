#!/usr/bin/env python3
"""Probe page HTML for script bundles and API endpoint patterns.

Fetches the lesson URL (unauthenticated fetch lands on the login
shell, which references the same app bundles), lists script srcs,
downloads same-origin JS bundles, and reports sanitized endpoint
path patterns. No credentials are used or printed.
"""
from __future__ import annotations

import re
import sys
from urllib.parse import urljoin, urlparse

import requests

LESSON_URL = ("https://www.karigoripathsala.com/my-courses/"
              "4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh/"
              "odhzay-prthmpart-2dwiteey")

PATTERNS = [
    re.compile(r"""["'`](/(?:api|v\d)/[A-Za-z0-9/_\-{}.$]+)["'`]"""),
    re.compile(r"""["'`](https?://[A-Za-z0-9.\-]+/(?:api|v\d)/[A-Za-z0-9/_\-{}.$]+)["'`]"""),
    re.compile(r"""baseURL\s*[:=]\s*["'`]([^"'`]+)["'`]"""),
    re.compile(r"""["'`]([A-Za-z0-9/_\-]*?(?:my-courses|courses|lessons|sections)[A-Za-z0-9/_\-{}.$]*)["'`]"""),
]


def main() -> int:
    session = requests.Session()
    session.headers.update({"User-Agent": "karigori-research/0.1"})
    resp = session.get(LESSON_URL, timeout=30)
    print(f"final_url_path={urlparse(resp.url).path} status={resp.status_code}")
    scripts = re.findall(r'<script[^>]+src="([^"]+)"', resp.text)
    print(f"script_count={len(scripts)}")
    for src in scripts:
        print(f"script: {urlparse(urljoin(resp.url, src)).path}")
    markers = [m for m in ("__NUXT__", "__NUXT_DATA__", "_nuxt", "__NEXT_DATA__", "_next")
               if m in resp.text]
    print(f"markers: {markers or 'none'}")

    found: set[str] = set()
    for src in scripts:
        url = urljoin(resp.url, src)
        if urlparse(url).netloc != urlparse(resp.url).netloc:
            continue
        try:
            body = session.get(url, timeout=30).text
        except requests.RequestException as exc:
            print(f"bundle fetch failed: {urlparse(url).path}: {exc}")
            continue
        for pattern in PATTERNS:
            for m in pattern.finditer(body):
                value = m.group(1)
                value = re.sub(r"(token|key|signature)=[^&\"']+", r"\1=<redacted>", value)
                found.add(value)
        print(f"bundle scanned: {urlparse(url).path} bytes={len(body)}")
    print("endpoint_patterns:")
    for value in sorted(found):
        print(f"  {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
