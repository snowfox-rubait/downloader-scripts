"""Provider-independent EdgeCourseBD RSC resolver."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

PUSH_RE = re.compile(r"self\.__next_f\.push\(\[1,")


@dataclass(frozen=True)
class TutorialRecord:
    course_public_id: int
    tutorial_id: int
    order_index: int
    path_ids: tuple[int, ...]
    indicator: str
    is_demo: bool
    provider_kind: str
    provider_locator: str | None
    link_fields: tuple[str, ...]


@dataclass(frozen=True)
class CourseRecord:
    course_public_id: int
    tutorials: tuple[TutorialRecord, ...]


def decode_flight(html: str) -> str:
    decoder = json.JSONDecoder()
    parts: list[str] = []
    for m in PUSH_RE.finditer(html):
        quote = html.find('"', m.end())
        if quote < 0:
            continue
        try:
            value, _ = decoder.raw_decode(html[quote:])
        except Exception:
            continue
        if isinstance(value, str):
            parts.append(value)
    return "".join(parts)


def _search_course(node, course_id: int):
    if isinstance(node, dict):
        if node.get("id") == course_id and any(k in node for k in ["sections", "section_headers", "modules", "tutorials", "intro_video_link", "total_lessons"]):
            return node
        for value in node.values():
            found = _search_course(value, course_id)
            if found is not None:
                return found
    elif isinstance(node, list):
        for value in node:
            found = _search_course(value, course_id)
            if found is not None:
                return found
    return None


def find_course_object(flight: str, course_id: int) -> dict:
    decoder = json.JSONDecoder()
    for m in re.finditer(r"\{", flight):
        i = m.start()
        snippet = flight[i:i + 80]
        if not (snippet.startswith('{"id":') or snippet.startswith('{"data":') or '"section_headers"' in flight[i:i + 500] or '"modules"' in flight[i:i + 500]):
            continue
        try:
            obj, _ = decoder.raw_decode(flight[i:])
        except Exception:
            continue
        found = _search_course(obj, course_id)
        if found is not None:
            return found
    raise ValueError(f"course object {course_id} not found")


def provider_kind(link: str | None) -> str:
    if not link:
        return "none"
    low = link.lower()
    if "player.vidinfra.com" in low:
        return "vidinfra"
    if "youtube" in low or "youtu.be" in low:
        return "youtube"
    if "vimeo" in low:
        return "vimeo"
    return "other"


def _is_tutorial(node: dict) -> bool:
    return "indicator" in node and "is_demo" in node and any(k in node for k in ["video_link", "pdf_link", "class_link", "exam_link", "redirect_link"])


def _walk(node, course_id: int, path: list[int], out: list[TutorialRecord]) -> None:
    if isinstance(node, dict):
        if _is_tutorial(node):
            link_fields = tuple(k for k in ["video_id", "video_link", "pdf_link", "class_link", "exam_link", "redirect_link", "thumb_link"] if node.get(k))
            out.append(TutorialRecord(
                course_public_id=course_id,
                tutorial_id=int(node["id"]),
                order_index=len(out),
                path_ids=tuple(path),
                indicator=str(node.get("indicator")),
                is_demo=bool(node.get("is_demo")),
                provider_kind=provider_kind(node.get("video_link")),
                provider_locator=node.get("video_link"),
                link_fields=link_fields,
            ))
            return
        next_path = path + [int(node["id"])] if isinstance(node.get("id"), int) else path
        for key in ["sections", "section_headers", "modules", "tutorials"]:
            value = node.get(key)
            if isinstance(value, list):
                for item in value:
                    _walk(item, course_id, next_path, out)
        for key, value in node.items():
            if key in {"sections", "section_headers", "modules", "tutorials"}:
                continue
            if isinstance(value, (dict, list)):
                _walk(value, course_id, next_path, out)
    elif isinstance(node, list):
        for item in node:
            _walk(item, course_id, path, out)


def resolve_course_html(html: str, public_course_id: int) -> CourseRecord:
    course = find_course_object(decode_flight(html), public_course_id)
    tutorials: list[TutorialRecord] = []
    _walk(course, public_course_id, [public_course_id], tutorials)
    return CourseRecord(public_course_id, tuple(tutorials))


def duplicate_tutorial_ids(course: CourseRecord) -> tuple[int, ...]:
    seen: set[int] = set()
    duplicates: list[int] = []
    for tutorial in course.tutorials:
        if tutorial.tutorial_id in seen and tutorial.tutorial_id not in duplicates:
            duplicates.append(tutorial.tutorial_id)
        seen.add(tutorial.tutorial_id)
    return tuple(duplicates)
