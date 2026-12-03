#!/usr/bin/env python3
"""Twelfth-stage probe: contents item shape + type distribution."""
from __future__ import annotations

from collections import Counter

import requests

API = "https://api.karigoripathsala.com/api/"
SLUG = "4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh"


def main() -> int:
    s = requests.Session()
    s.headers.update({"User-Agent": "karigori-research/0.1", "Accept": "application/json"})
    data = s.get(API + f"courses/{SLUG}", timeout=30).json()
    types = Counter()
    total = 0
    sample_keys = None
    video_keys = None
    for section in data.get("sections", []):
        for item in section.get("contents", []):
            total += 1
            types[str(item.get("type"))] += 1
            if sample_keys is None:
                sample_keys = sorted(item.keys())
            if isinstance(item.get("video"), dict) and video_keys is None:
                video_keys = sorted(item["video"].keys())
        for sub in section.get("sections", []) or []:
            for item in sub.get("contents", []) or []:
                total += 1
                types[str(item.get("type"))] += 1
    print(f"sections={len(data.get('sections', []))} contents_total={total}")
    print(f"type_distribution={dict(types)}")
    print(f"content_keys={sample_keys}")
    print(f"video_keys_in_outline={video_keys}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
