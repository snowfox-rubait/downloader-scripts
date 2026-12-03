#!/usr/bin/env python3
"""Fifth-stage probe: runtime config apiBaseUrl + endpoint literals."""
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
    for term in ("apiBaseUrl", "api_base", "NUXT", "config"):
        for m in re.finditer(re.escape(term), resp.text):
            print(f"html {term}: ...{sanitize(resp.text[max(0, m.start()-80):m.start()+160])}...")
            break
    m = re.search(r"apiBaseUrl\s*[:=]\s*[\"']([^\"']+)[\"']", resp.text)
    print(f"apiBaseUrl_in_html: {m.group(1) if m else 'not found'}")

    main = s.get(BASE + "/_nuxt/BMLwitc1.js", timeout=60).text
    for m in re.finditer(r"apiBaseUrl", main):
        print(f"main apiBaseUrl: ...{sanitize(main[max(0, m.start()-100):m.start()+160])}...")
    # Endpoint-ish string literals across main bundle
    lits = sorted({m.group(1) for m in re.finditer(
        r"""["'`]([A-Za-z0-9_\-./${}]+(?:course|content|lesson|section|my-course)[A-Za-z0-9_\-./${}]*)["'`]""", main)})
    print("main_endpoint_literals:")
    for lit in lits[:60]:
        print(f"  {sanitize(lit)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
