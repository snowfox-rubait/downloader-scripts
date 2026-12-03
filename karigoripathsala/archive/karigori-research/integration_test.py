#!/usr/bin/env python3
"""Integration tests for the Karigori Pathsala extractor POC.

Metadata/simulation only: nothing is downloaded. Checks:
  1. Unauthenticated content fetch is rejected (403 expected).
  2. Empty/expired cookies behave like unauthenticated (expected).
  3. Public course outline lists typed contents in order.
  4. yt-dlp YoutubeIE metadata for the verified sample video.
  5. Plugin delegation on a fixture lesson payload.
  6. With --cookies: real authenticated lesson extraction, yt-dlp
     metadata for the extracted video, and course playlist build.

Usage:
  python integration_test.py [--cookies cookies.txt]
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from authentication import SessionExpired, api_get, build_session
from course_parser import flatten_contents
from playlist import build_playlist
from video_extractor import extract_lesson_api

COURSE_SLUG = "4th-semester-full-course-chbite-likha-dipartment-gulor-jnz-delivari-carj-sh"
ITEM_SLUG = "odhzay-prthmpart-2dwiteey"
LESSON_URL = f"https://www.karigoripathsala.com/my-courses/{COURSE_SLUG}/{ITEM_SLUG}"
COURSE_URL = f"https://www.karigoripathsala.com/my-courses/{COURSE_SLUG}"
SAMPLE_VIDEO_ID = "NhhwoTlhAa0"

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}".rstrip())


def check_unauthenticated() -> None:
    session = build_session()
    try:
        api_get(session, f"content/{ITEM_SLUG}")
        check("unauthenticated content rejected", False, "request unexpectedly succeeded")
    except SessionExpired:
        check("unauthenticated content rejected", True, "403 as expected")
    except Exception as exc:
        check("unauthenticated content rejected", False, f"unexpected error: {exc}")


def check_empty_cookies() -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
        fh.write("# Netscape HTTP Cookie File\n")
        path = fh.name
    session = build_session(path)
    try:
        api_get(session, f"content/{ITEM_SLUG}")
        check("empty cookies rejected", False, "request unexpectedly succeeded")
    except SessionExpired:
        check("empty cookies rejected", True, "403 as expected")
    except Exception as exc:
        check("empty cookies rejected", False, f"unexpected error: {exc}")


def check_outline() -> None:
    session = build_session()
    try:
        course = api_get(session, f"courses/{COURSE_SLUG}")
        items = flatten_contents(course)
        videos = [i for i in items if i.get("type") == "video"]
        check("public course outline", bool(items) and bool(videos),
              f"contents={len(items)} videos={len(videos)}")
    except Exception as exc:
        check("public course outline", False, f"error: {exc}")


def youtube_metadata(video_id: str) -> dict:
    from yt_dlp import YoutubeDL

    with YoutubeDL({"quiet": True, "no_warnings": True, "skip_download": True}) as ydl:
        return ydl.extract_info(
            f"https://www.youtube.com/watch?v={video_id}", download=False)


def check_youtube_metadata() -> None:
    try:
        info = youtube_metadata(SAMPLE_VIDEO_ID)
        ok = info.get("id") == SAMPLE_VIDEO_ID and bool(info.get("duration"))
        check("youtube metadata", ok,
              f"id={info.get('id')} duration={info.get('duration')}")
    except Exception as exc:
        check("youtube metadata", False, f"error: {exc}")


def check_plugin_delegation() -> None:
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from yt_dlp_plugins.extractor.karigoripathsala import _video_from_lesson
        from yt_dlp.extractor.youtube import YoutubeIE

        detected = _video_from_lesson({"video": {
            "source": "youtube",
            "link": f"https://www.youtube.com/watch?v={SAMPLE_VIDEO_ID}",
            "embedded": None}})
        ok = bool(detected) and detected[0] == "Youtube" and YoutubeIE.suitable(detected[1])
        check("plugin delegation", ok, f"detected={detected}")
    except Exception as exc:
        check("plugin delegation", False, f"error: {exc}")


def check_authenticated(cookies_path: str) -> None:
    session = build_session(cookies_path)
    try:
        result = extract_lesson_api(session, LESSON_URL, ITEM_SLUG)
        ok = bool(result) and result.get("id") == SAMPLE_VIDEO_ID
        check("authenticated lesson extraction", ok, f"result={result}")
        if ok:
            info = youtube_metadata(result["id"])
            check("authenticated youtube metadata",
                  info.get("id") == SAMPLE_VIDEO_ID,
                  f"title={info.get('title')!r}")
    except SessionExpired as exc:
        check("authenticated lesson extraction", False, f"session rejected: {exc}")
        return
    except Exception as exc:
        check("authenticated lesson extraction", False, f"error: {exc}")
        return
    try:
        playlist = build_playlist(session, COURSE_URL)
        entries = playlist["entries"]
        ordered = [e["playlist_index"] for e in entries] == sorted(
            e["playlist_index"] for e in entries)
        check("course playlist", bool(entries) and ordered,
              f"entries={len(entries)} skipped={len(playlist['skipped'])}")
    except Exception as exc:
        check("course playlist", False, f"error: {exc}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cookies", help="Netscape cookies.txt from a logged-in browser")
    args = parser.parse_args()

    check_unauthenticated()
    check_empty_cookies()
    check_outline()
    check_youtube_metadata()
    check_plugin_delegation()
    if args.cookies:
        check_authenticated(args.cookies)
    else:
        print("[SKIP] authenticated checks (no --cookies file supplied)")

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"\n{passed}/{len(RESULTS)} checks passed")
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
