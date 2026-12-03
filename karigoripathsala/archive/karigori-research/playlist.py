"""Course-level playlist discovery via the API outline.

GET courses/{slug} exposes every item with its type, so non-video
items are filtered without probing each page. Video entries keep
course order, titles, and section context; skipped items are
reported with reasons.
"""
from __future__ import annotations

from authentication import api_get
from course_parser import flatten_contents, parse_course_url
from video_extractor import extract_lesson_api


def build_playlist(session, course_url: str) -> dict:
    course_slug, _ = parse_course_url(course_url)
    course = api_get(session, f"courses/{course_slug}")
    entries: list[dict] = []
    skipped: list[dict] = []
    for index, item in enumerate(flatten_contents(course), start=1):
        base = {
            "url": f"https://www.karigoripathsala.com/my-courses/{course_slug}/{item['slug']}",
            "slug": item["slug"],
            "title": item.get("title") or item["slug"],
            "index": index,
        }
        if item.get("type") != "video":
            skipped.append({**base, "reason": f"non-video item (type={item.get('type')})"})
            continue
        try:
            result = extract_lesson_api(session, base["url"], item["slug"], title=base["title"])
        except Exception as exc:
            skipped.append({**base, "reason": f"fetch failed: {exc}"})
            continue
        if result is None:
            skipped.append({**base, "reason": "no video found in lesson data"})
            continue
        entries.append({**result, "playlist_index": index,
                        "section_title": item.get("section_title")})
    return {
        "_type": "playlist",
        "id": course_slug,
        "title": course.get("title") or course_slug,
        "entries": entries,
        "skipped": skipped,
    }
