#!/usr/bin/env python3
"""List enrolled Karigori Pathsala courses and resolve video links.

Uses a user-exported cookies.txt only to derive the Karigori API
Bearer token from the `token` cookie. The token value is never
printed. Output JSON contains provider links, so treat it as
private (unlisted links are sensitive).

Verified endpoints:
  GET my-course          -> enrolled courses for the account
  GET courses/{slug}     -> public outline with typed contents
  GET content/{slug}     -> authenticated lesson detail
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from authentication import SessionExpired, api_get, build_session, extract_token
from course_parser import flatten_contents, parse_course_url
from lesson_parser import detect_video_from_api, detect_video_in_text

VIMEO_FULL_URL = re.compile(r"https?://[^\s\"'<>]*vimeo\.com/[^\s\"'<>]+")


def extract_course_refs(payload) -> list[dict]:
    """Extract ordered {slug,title} course refs from my-course payloads."""
    items = []
    if isinstance(payload, dict) and isinstance(payload.get("data"), list):
        items = payload["data"]
    elif isinstance(payload, list):
        items = payload
    else:
        items = _find_course_like(payload)
    refs: list[dict] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        course = item.get("course") if isinstance(item.get("course"), dict) else {}
        slug = item.get("slug") or course.get("slug") or item.get("course_slug")
        if not slug or slug in seen:
            continue
        seen.add(slug)
        refs.append({
            "slug": slug,
            "title": item.get("title") or course.get("title") or slug,
        })
    return refs


def _find_course_like(obj) -> list[dict]:
    found: list[dict] = []
    if isinstance(obj, dict):
        if obj.get("slug") and (obj.get("title") or obj.get("course")):
            found.append(obj)
        for value in obj.values():
            found.extend(_find_course_like(value))
    elif isinstance(obj, list):
        for value in obj:
            found.extend(_find_course_like(value))
    return found


def provider_from_lesson(lesson: dict) -> dict | None:
    if isinstance(lesson.get("data"), dict):
        lesson = lesson["data"]
    detected = detect_video_from_api(lesson)
    video = lesson.get("video") or {}
    raw = video.get("link") or video.get("embedded") or ""
    if detected is None and raw:
        detected = detect_video_in_text(raw)
    if detected is None:
        return None
    provider_url = detected["url"]
    if detected["provider"] == "vimeo":
        m = VIMEO_FULL_URL.search(raw)
        if m:
            provider_url = m.group(0)
    return {
        "provider": detected["provider"],
        "provider_id": detected["id"],
        "provider_url": provider_url,
        "source": video.get("source"),
    }


def list_course(session, ref: dict, *, resolve_videos: bool,
                max_videos: int | None, sleep_s: float) -> dict:
    slug = ref["slug"]
    course = api_get(session, f"courses/{slug}")
    items_out: list[dict] = []
    resolved = 0
    attempted = 0
    errors = 0
    for index, item in enumerate(flatten_contents(course), start=1):
        record = {
            "index": index,
            "section_title": item.get("section_title"),
            "title": item.get("title") or item.get("slug"),
            "slug": item.get("slug"),
            "type": item.get("type"),
            "paid": item.get("paid"),
            "available_from": item.get("available_from"),
            "karigori_url": f"https://www.karigoripathsala.com/my-courses/{slug}/{item.get('slug')}",
            "status": "listed",
        }
        if item.get("type") == "video" and resolve_videos:
            if max_videos is not None and attempted >= max_videos:
                record["status"] = "not_resolved_limit"
            else:
                attempted += 1
                try:
                    lesson = api_get(session, f"content/{item['slug']}")
                    provider = provider_from_lesson(lesson)
                    if provider:
                        record.update(provider)
                        record["status"] = "resolved"
                        resolved += 1
                    else:
                        record["status"] = "no_provider_found"
                        errors += 1
                except SessionExpired as exc:
                    record["status"] = "error"
                    record["error"] = str(exc)
                    errors += 1
                except Exception as exc:  # per-item failure must not kill the run
                    record["status"] = "error"
                    record["error"] = f"{type(exc).__name__}: {exc}"
                    errors += 1
                if sleep_s:
                    time.sleep(sleep_s)
        items_out.append(record)
    counts: dict[str, int] = {}
    for record in items_out:
        counts[str(record["type"])] = counts.get(str(record["type"]), 0) + 1
    return {
        "slug": slug,
        "title": course.get("title") or ref.get("title") or slug,
        "counts": counts,
        "resolved_videos": resolved,
        "errors": errors,
        "items": items_out,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cookies", default="cookies.txt",
                        help="Netscape cookies.txt exported from a logged-in browser")
    parser.add_argument("--course", action="append", default=[],
                        help="Course slug or my-courses URL to include if my-course is empty")
    parser.add_argument("--out", default="enrolled_courses.json")
    parser.add_argument("--max-videos", type=int, default=None,
                        help="Resolve at most this many videos per course")
    parser.add_argument("--no-resolve", action="store_true",
                        help="Only list outline metadata; do not call content/{slug}")
    parser.add_argument("--sleep", type=float, default=0.15,
                        help="Seconds to sleep between content calls")
    args = parser.parse_args()

    session = build_session(args.cookies)
    token_present = bool(extract_token(session.cookies))
    print(f"token_cookie_present={str(token_present).lower()}")
    if not token_present:
        print("No Karigori token cookie found. Re-export cookies from a logged-in browser.")
        return 2

    refs: list[dict] = []
    try:
        payload = api_get(session, "my-course")
        refs = extract_course_refs(payload)
        print(f"my_course_refs={len(refs)}")
    except SessionExpired as exc:
        print(f"my-course rejected: {exc}")
        return 2
    except Exception as exc:
        print(f"my-course failed: {type(exc).__name__}: {exc}")

    if not refs:
        for value in args.course:
            slug, _ = parse_course_url(value) if value.startswith("http") else (value, None)
            refs.append({"slug": slug, "title": slug})
    if not refs:
        print("No enrolled course refs found and no --course fallback supplied.")
        return 2

    courses = []
    for ref in refs:
        try:
            course = list_course(
                session, ref,
                resolve_videos=not args.no_resolve,
                max_videos=args.max_videos,
                sleep_s=args.sleep,
            )
        except Exception as exc:
            print(f"course {ref['slug']}: failed: {type(exc).__name__}: {exc}")
            continue
        courses.append(course)
        print(f"course {course['slug']}: counts={course['counts']} "
              f"resolved_videos={course['resolved_videos']} errors={course['errors']}")

    out = {"courses": courses}
    Path(args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {args.out} courses={len(courses)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
