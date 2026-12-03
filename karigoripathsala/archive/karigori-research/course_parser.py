"""Course structure from the Karigori Pathsala API.

Verified 2026-12-03:
  GET https://api.karigoripathsala.com/api/courses/{course-slug}
  -> {id, title, slug, sections: [{id, title, slug, contents:
     [{id, course_id, section_id, slug, title, type, paid,
       available_from}], sections: [...]}]}
  Item types: video, pdf, link, live. The outline carries no video
  data; lesson detail comes from GET content/{content-slug}.
URL pattern: /my-courses/{course-slug}/{item-slug}.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

_ITEM_RE = re.compile(r"/my-courses/(?P<course>[^/?#]+)/(?P<item>[^/?#]+)")


def parse_course_url(url: str) -> tuple[str, str | None]:
    """Return (course_slug, item_slug or None) for a my-courses URL."""
    path = urlparse(url).path
    m = _ITEM_RE.search(path)
    if m:
        return m.group("course"), m.group("item")
    m = re.search(r"/my-courses/(?P<course>[^/?#]+)", path)
    if m:
        return m.group("course"), None
    raise ValueError(f"Not a Karigori Pathsala course URL: {url}")


def flatten_contents(course: dict) -> list[dict]:
    """Ordered contents across sections and nested sub-sections."""
    items: list[dict] = []

    def walk(section: dict) -> None:
        for item in section.get("contents") or []:
            items.append({**item, "section_title": section.get("title")})
        for sub in section.get("sections") or []:
            walk(sub)

    for section in course.get("sections") or []:
        walk(section)
    return items


def video_items(course: dict, course_slug: str) -> list[dict]:
    """Playlist-ready video items in course order."""
    entries = []
    for index, item in enumerate(flatten_contents(course), start=1):
        if item.get("type") != "video":
            continue
        entries.append({
            "url": f"https://www.karigoripathsala.com/my-courses/{course_slug}/{item['slug']}",
            "slug": item["slug"],
            "title": item.get("title") or item["slug"],
            "playlist_index": index,
            "section_title": item.get("section_title"),
        })
    return entries
