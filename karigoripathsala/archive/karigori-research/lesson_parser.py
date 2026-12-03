"""Extract the video reference from a Karigori Pathsala lesson.

Verified API shape (2026-12-03): GET content/{content-slug} returns
a lesson object whose `video` field is {source, link, embedded}:
source "youtube" carries the YouTube link/ID in `link`; source
"embedded" carries embed HTML in `embedded`. The player is Plyr
driving a youtube-nocookie iframe. HTML parsing remains as a
fallback for page payloads.
"""
from __future__ import annotations

import json
import re

_YT_ID = r"([A-Za-z0-9_-]{11})"
_YOUTUBE_PATTERNS = [
    re.compile(r"youtube\.com/embed/" + _YT_ID),
    re.compile(r"youtube-nocookie\.com/embed/" + _YT_ID),
    re.compile(r"youtube\.com/watch\?[^\"' ]*v=" + _YT_ID),
    re.compile(r"youtu\.be/" + _YT_ID),
    re.compile(r'"(?:videoId|youtubeId)"\s*:\s*"' + _YT_ID + '"'),
    re.compile(r"^" + _YT_ID + r"$"),
]
_VIMEO_PATTERNS = [
    re.compile(r"player\.vimeo\.com/video/(\d+)"),
    re.compile(r"vimeo\.com/(\d+)"),
]


def detect_video_in_text(text: str) -> dict | None:
    for pattern in _YOUTUBE_PATTERNS:
        m = pattern.search(text)
        if m:
            return _youtube(m.group(1))
    for pattern in _VIMEO_PATTERNS:
        m = pattern.search(text)
        if m:
            return {"provider": "vimeo", "id": m.group(1),
                    "url": f"https://vimeo.com/{m.group(1)}", "ie_key": "Vimeo"}
    return None


def detect_video_from_api(lesson: dict) -> dict | None:
    video = lesson.get("video") or {}
    source = video.get("source")
    if source == "youtube" and video.get("link"):
        return detect_video_in_text(video["link"])
    if source == "embedded" and video.get("embedded"):
        return detect_video_in_text(video["embedded"])
    for key in ("link", "embedded"):
        if video.get(key):
            found = detect_video_in_text(video[key])
            if found:
                return found
    return None


def detect_video(html: str) -> dict | None:
    found = detect_video_in_text(html)
    if found:
        return found
    for payload in _embedded_json(html):
        found = _find_video(payload)
        if found:
            return found
    return None


def _youtube(video_id: str) -> dict:
    return {"provider": "youtube", "id": video_id,
            "url": youtube_watch_url(video_id), "ie_key": "Youtube"}


def extract_youtube_id(html: str) -> str | None:
    video = detect_video(html)
    return video["id"] if video and video["provider"] == "youtube" else None


def _embedded_json(html: str):
    for m in re.finditer(r'<script[^>]+id="__(?:NEXT|NUXT)_DATA__"[^>]*>(.*?)</script>', html, re.S):
        try:
            yield json.loads(m.group(1))
        except json.JSONDecodeError:
            continue


def _find_video(obj) -> dict | None:
    if isinstance(obj, str):
        return detect_video_in_text(obj)
    if isinstance(obj, dict):
        for value in obj.values():
            found = _find_video(value)
            if found:
                return found
    if isinstance(obj, list):
        for value in obj:
            found = _find_video(value)
            if found:
                return found
    return None


def extract_title(html: str) -> str | None:
    m = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
    if m:
        title = re.sub(r"\s+", " ", m.group(1)).strip()
        return title or None
    return None


def youtube_watch_url(video_id: str) -> str:
    return f"https://www.youtube.com/watch?v={video_id}"
