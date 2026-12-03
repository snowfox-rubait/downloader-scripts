"""Turn a Karigori Pathsala lesson into a yt-dlp delegation result.

Primary path (verified 2026-12-03): GET content/{slug} on the API,
read video.source/video.link, delegate to the provider extractor
via a transparent URL result. HTML parsing is the fallback.
"""
from __future__ import annotations

from authentication import api_get
from lesson_parser import detect_video, detect_video_from_api, extract_title


def extract_lesson_api(session, lesson_url: str, item_slug: str,
                       title: str | None = None) -> dict | None:
    lesson = api_get(session, f"content/{item_slug}")
    if isinstance(lesson.get("data"), dict):
        lesson = lesson["data"]
    video = detect_video_from_api(lesson)
    if not video:
        return None
    return {
        "_type": "url_transparent",
        "url": video["url"],
        "ie_key": video["ie_key"],
        "id": video["id"],
        "title": title or lesson.get("title"),
        "webpage_url": lesson_url,
    }


def extract_lesson(html: str, lesson_url: str, title: str | None = None) -> dict | None:
    video = detect_video(html)
    if not video:
        return None
    return {
        "_type": "url_transparent",
        "url": video["url"],
        "ie_key": video["ie_key"],
        "id": video["id"],
        "title": title or extract_title(html),
        "webpage_url": lesson_url,
    }
