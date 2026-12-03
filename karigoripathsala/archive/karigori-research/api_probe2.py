#!/usr/bin/env python3
"""Second-stage probe: Nuxt payload config + bundle chunk/API contexts.

Prints sanitized strings only (hosts, paths, key names). No
credentials are used or printed.
"""
from __future__ import annotations

import json
import re
from urllib.parse import urljoin, urlparse

import requests

LESSON_URL = ("https://www.karigoripathsala.com/my-courses/"
              "4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh/"
              "odhzay-prthmpart-2dwiteey")


def sanitize(text: str) -> str:
    text = re.sub(r"(token|key|signature|password)=[^&\"'\s]+", r"\1=<redacted>", text, flags=re.I)
    return text[:160]


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1"})
    resp = s.get(LESSON_URL, timeout=30)

    m = re.search(r'<script[^>]+id="__NUXT_DATA__"[^>]*>(.*?)</script>', resp.text, re.S)
    if m:
        try:
            data = json.loads(m.group(1))
            strings = [x for x in data if isinstance(x, str)] if isinstance(data, list) else []
            interesting = sorted({x for x in strings
                                  if re.search(r"api|https?://|base|sanctum|bearer", x, re.I)})
            print("nuxt_payload_strings:")
            for x in interesting[:40]:
                print(f"  {sanitize(x)}")
        except json.JSONDecodeError:
            print("nuxt_payload: unparsable")

    scripts = re.findall(r'<script[^>]+src="([^"]+)"', resp.text)
    for src in scripts:
        url = urljoin(resp.url, src)
        if "/_nuxt/" not in url:
            continue
        body = s.get(url, timeout=60).text
        hosts = sorted({urlparse(u).netloc for u in re.findall(r"https?://[A-Za-z0-9.\-]+", body)})
        print("bundle_hosts:")
        for h in hosts:
            print(f"  {h}")
        for term in ("my-courses-myCourseSlug", "apiBase", "baseURL", "/api/", "sanctum",
                     "Authorization", "Bearer", "useFetch", "$fetch", "youtube", "videoId"):
            hits = [m.start() for m in re.finditer(re.escape(term), body)]
            print(f"term {term}: {len(hits)} hits")
            for pos in hits[:3]:
                print(f"  ...{sanitize(body[max(0, pos-60):pos+100])}...")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
