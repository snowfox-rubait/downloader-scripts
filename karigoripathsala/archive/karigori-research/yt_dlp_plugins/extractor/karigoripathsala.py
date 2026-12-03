"""Karigori Pathsala extractor (research plugin, not yet upstreamed).

Verified 2026-12-03 against the live site:
- API base https://api.karigoripathsala.com/api/ (Nuxt runtime config).
- GET courses/{course-slug} is public and returns sections with
  typed contents (video/pdf/link/live) but no video data.
- GET content/{content-slug} requires auth and returns
  video: {source, link, embedded}; source "youtube" carries the
  YouTube link, "embedded" carries embed HTML. The player is Plyr
  over a youtube-nocookie iframe.
- Auth: the frontend keeps its API token in a cookie named "token"
  and sends it as `Authorization: Bearer <token>`. A cookies file
  exported from a logged-in browser therefore authenticates both
  the cookie jar and the API header.

The extractor delegates playback to the provider's own extractor
(YouTube verified; Vimeo recognized defensively) via a transparent
URL result. No download logic is duplicated.
"""
from __future__ import annotations

import json
import re
from urllib.parse import unquote

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import ExtractorError

API_BASE = "https://api.karigoripathsala.com/api/"
TOKEN_COOKIE = "token"

_YT_ID = r"([A-Za-z0-9_-]{11})"
_YOUTUBE_PATTERNS = [
    re.compile(r"youtube\.com/embed/" + _YT_ID),
    re.compile(r"youtube-nocookie\.com/embed/" + _YT_ID),
    re.compile(r"youtube\.com/watch\?[^\"' ]*v=" + _YT_ID),
    re.compile(r"youtu\.be/" + _YT_ID),
    re.compile(r"^" + _YT_ID + r"$"),
]
_VIMEO_PATTERNS = [
    re.compile(r"https?://(?:www\.)?vimeo\.com/(\d+)(?:/([A-Za-z0-9]+))?"),
    re.compile(r"player\.vimeo\.com/video/(\d+)"),
    re.compile(r"vimeo\.com/(\d+)"),
]


def _detect_video(text):
    if not text:
        return None
    for pattern in _YOUTUBE_PATTERNS:
        m = pattern.search(text)
        if m:
            return "Youtube", f"https://www.youtube.com/watch?v={m.group(1)}", m.group(1)
    for pattern in _VIMEO_PATTERNS:
        m = pattern.search(text)
        if m:
            url = m.group(0) if m.group(0).startswith("http") else f"https://vimeo.com/{m.group(1)}"
            return "Vimeo", url, m.group(1)
    return None


def _video_from_lesson(lesson):
    video = lesson.get("video") or {}
    source = video.get("source")
    if source == "youtube":
        return _detect_video(video.get("link"))
    if source == "embedded":
        return _detect_video(video.get("embedded"))
    return _detect_video(video.get("link")) or _detect_video(video.get("embedded"))


class _KarigoriPathsalaBaseIE(InfoExtractor):
    def _api_headers(self):
        headers = {"Accept": "application/json"}
        cookies = self._get_cookies("https://www.karigoripathsala.com/")
        morsel = cookies.get(TOKEN_COOKIE) if hasattr(cookies, "get") else None
        token = getattr(morsel, "value", morsel)
        if token:
            headers["Authorization"] = f"Bearer {unquote(token)}"
        return headers

    def _api_get(self, path, video_id):
        webpage = self._download_webpage(
            API_BASE + path, video_id, headers=self._api_headers(),
            expected_status=(200, 401, 403), fatal=False)
        if not webpage:
            return None
        try:
            return json.loads(webpage)
        except ValueError:
            return None


class KarigoriPathsalaIE(_KarigoriPathsalaBaseIE):
    _VALID_URL = r"https?://(?:www\.)?karigoripathsala\.com/my-courses/(?P<course>[^/?#]+)/(?P<id>[^/?#]+)"
    _TESTS = [{
        "url": "https://www.karigoripathsala.com/my-courses/4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh/odhzay-prthmpart-2dwiteey",
        "only_matching": True,
    }]

    def _real_extract(self, url):
        course_slug, content_slug = self._match_valid_url(url).group("course", "id")
        lesson = self._api_get(f"content/{content_slug}", content_slug)
        if isinstance(lesson, dict) and isinstance(lesson.get("data"), dict):
            lesson = lesson["data"]
        if not isinstance(lesson, dict) or "video" not in lesson:
            raise ExtractorError(
                "Karigori Pathsala returned no lesson data. The session may be "
                "expired or the account is not subscribed to this course; "
                "re-export cookies from a logged-in browser.", expected=True)
        detected = _video_from_lesson(lesson)
        if not detected:
            raise ExtractorError(
                f"No supported video found in lesson {content_slug}", expected=True)
        ie_key, video_url, video_id = detected
        return {
            "_type": "url_transparent",
            "url": video_url,
            "ie_key": ie_key,
            "id": video_id,
            "title": lesson.get("title"),
            "webpage_url": url,
        }


class KarigoriPathsalaCourseIE(_KarigoriPathsalaBaseIE):
    _VALID_URL = r"https?://(?:www\.)?karigoripathsala\.com/my-courses/(?P<id>[^/?#]+)/?$"
    _TESTS = [{
        "url": "https://www.karigoripathsala.com/my-courses/4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh",
        "only_matching": True,
    }]

    def _real_extract(self, url):
        course_slug = self._match_id(url)
        course = self._api_get(f"courses/{course_slug}", course_slug)
        if not isinstance(course, dict) or "sections" not in course:
            raise ExtractorError(
                f"Karigori Pathsala course not found: {course_slug}", expected=True)
        entries = []
        for item in self._flatten(course):
            if item.get("type") != "video":
                continue
            entries.append({
                "_type": "url",
                "url": f"https://www.karigoripathsala.com/my-courses/{course_slug}/{item['slug']}",
                "ie_key": "KarigoriPathsala",
                "id": item["slug"],
                "title": item.get("title"),
            })
        return {
            "_type": "playlist",
            "id": course_slug,
            "title": course.get("title") or course_slug,
            "entries": entries,
        }

    @staticmethod
    def _flatten(course):
        items = []

        def walk(section):
            items.extend(section.get("contents") or [])
            for sub in section.get("sections") or []:
                walk(sub)

        for section in course.get("sections") or []:
            walk(section)
        return items
