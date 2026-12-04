"""Phase 9A course catalog and download manifest.

Catalog generation is total and offline: it never calls ProviderRouter,
yt-dlp compatibility, player-config parsing, signing, KMS, or network code.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Protocol

from edgecourse_offline.resolver import decode_flight, find_course_object, provider_kind, resolve_course_html

SCHEMA_VERSION = 1
SUPPORTED_PROVIDERS = {"youtube", "vimeo"}


@dataclass(frozen=True)
class EnrollmentRecord:
    enrollment_id: int
    title: str
    public_course_id: int | None
    mapping_status: str = "mapping_unverified"
    mapping_method: str = "unverified"


class EnrollmentCatalogProvider(Protocol):
    def list_enrollments(self) -> tuple[EnrollmentRecord, ...]: ...


class CourseHtmlProvider(Protocol):
    def get_course_html(self, public_course_id: int) -> str: ...


@dataclass(frozen=True)
class StaticEnrollmentCatalogProvider:
    records: tuple[EnrollmentRecord, ...]

    def list_enrollments(self) -> tuple[EnrollmentRecord, ...]:
        return self.records


@dataclass(frozen=True)
class SavedHtmlProvider:
    html_dir: Path

    def get_course_html(self, public_course_id: int) -> str:
        return (self.html_dir / f"course_{public_course_id}.html").read_text(encoding="utf-8", errors="ignore")


@dataclass(frozen=True)
class CatalogTutorial:
    order_index: int
    tutorial_id: int
    title: str
    path: tuple[dict, ...]
    indicator: str
    is_demo: bool
    provider_kind: str
    eligibility: str
    blocked_reason: str | None
    link_fields: tuple[str, ...]
    provider_url: str | None = None
    locator_sha256: str | None = None


@dataclass(frozen=True)
class CatalogCourse:
    enrollment_id: int
    public_course_id: int | None
    title: str
    mapping_status: str
    mapping_method: str
    source_html_sha256: str | None
    tutorials: tuple[CatalogTutorial, ...]


def _title(node: dict, fallback: str) -> str:
    for key in ("name", "title", "label"):
        value = node.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return fallback


def _is_tutorial(node: dict) -> bool:
    return "indicator" in node and "is_demo" in node and any(k in node for k in ["video_link", "pdf_link", "class_link", "exam_link", "redirect_link"])


def classify(provider: str, indicator: str, mapping_status: str) -> tuple[str, str | None]:
    if mapping_status != "verified":
        return "mapping_unverified", "enrollment mapping not verified"
    if indicator != "video":
        return "catalog_only_non_video", None
    if provider == "vidinfra":
        return "blocked_unresolved_kms_auth", "unresolved_kms_auth"
    if provider in SUPPORTED_PROVIDERS:
        return "eligible_supported", None
    return "unsupported_provider", "unsupported provider"


def _walk(node, path: list[dict], out: list[dict]) -> None:
    if isinstance(node, dict):
        if _is_tutorial(node):
            out.append({"node": node, "path": tuple(path)})
            return
        next_path = path
        if isinstance(node.get("id"), int):
            next_path = path + [{"id": int(node["id"]), "title": _title(node, f"id-{node['id']}")}]
        for key in ["sections", "section_headers", "modules", "tutorials"]:
            value = node.get(key)
            if isinstance(value, list):
                for item in value:
                    _walk(item, next_path, out)
        for key, value in node.items():
            if key in {"sections", "section_headers", "modules", "tutorials"}:
                continue
            if isinstance(value, (dict, list)):
                _walk(value, next_path, out)
    elif isinstance(node, list):
        for item in node:
            _walk(item, path, out)


def extract_catalog_course(enrollment: EnrollmentRecord, html: str | None) -> CatalogCourse:
    if enrollment.public_course_id is None or html is None:
        return CatalogCourse(enrollment.enrollment_id, enrollment.public_course_id, enrollment.title, enrollment.mapping_status, enrollment.mapping_method, None, ())
    course = find_course_object(decode_flight(html), enrollment.public_course_id)
    raw: list[dict] = []
    _walk(course, [{"id": enrollment.public_course_id, "title": _title(course, enrollment.title)}], raw)
    tutorials = []
    for index, item in enumerate(raw):
        node = item["node"]
        provider = provider_kind(node.get("video_link"))
        eligibility, blocked_reason = classify(provider, str(node.get("indicator")), enrollment.mapping_status)
        locator = node.get("video_link")
        tutorials.append(CatalogTutorial(
            order_index=index,
            tutorial_id=int(node["id"]),
            title=_title(node, f"lesson-{node['id']}"),
            path=item["path"],
            indicator=str(node.get("indicator")),
            is_demo=bool(node.get("is_demo")),
            provider_kind=provider,
            eligibility=eligibility,
            blocked_reason=blocked_reason,
            link_fields=tuple(k for k in ["video_id", "video_link", "pdf_link", "class_link", "exam_link", "redirect_link", "thumb_link"] if node.get(k)),
            provider_url=locator if eligibility == "eligible_supported" else None,
            locator_sha256=hashlib.sha256(locator.encode()).hexdigest() if locator and eligibility != "eligible_supported" else None,
        ))
    return CatalogCourse(
        enrollment.enrollment_id,
        enrollment.public_course_id,
        _title(course, enrollment.title),
        enrollment.mapping_status,
        enrollment.mapping_method,
        hashlib.sha256(html.encode()).hexdigest(),
        tuple(tutorials),
    )


def build_catalog(enrollment_provider: EnrollmentCatalogProvider, html_provider: CourseHtmlProvider) -> dict:
    courses = []
    for enrollment in enrollment_provider.list_enrollments():
        html = html_provider.get_course_html(enrollment.public_course_id) if enrollment.public_course_id is not None else None
        courses.append(extract_catalog_course(enrollment, html))
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "courses": [asdict(c) for c in courses],
    }


def slug(text: str, fallback: str = "untitled") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return cleaned[:60] or fallback


def build_manifest(catalog: dict) -> list[dict]:
    manifest = []
    for course in catalog["courses"]:
        ids = [t["tutorial_id"] for t in course["tutorials"]]
        if len(ids) != len(set(ids)):
            continue
        if course["mapping_status"] != "verified":
            continue
        course_slug = slug(course["title"], f"course-{course['public_course_id']}")
        for tutorial in course["tutorials"]:
            if tutorial["eligibility"] != "eligible_supported" or not tutorial.get("provider_url"):
                continue
            locator_hash = hashlib.sha256(tutorial["provider_url"].encode()).hexdigest()
            key_material = "|".join(str(x) for x in [course["enrollment_id"], course["public_course_id"], tutorial["tutorial_id"], tutorial["provider_kind"], locator_hash])
            manifest.append({
                "idempotency_key": hashlib.sha256(key_material.encode()).hexdigest(),
                "enrollment_id": course["enrollment_id"],
                "public_course_id": course["public_course_id"],
                "tutorial_id": tutorial["tutorial_id"],
                "provider_kind": tutorial["provider_kind"],
                "is_demo": tutorial["is_demo"],
                "requires_fresh_proof": not tutorial["is_demo"],
                "url": tutorial["provider_url"],
                "output": f"downloads/{course['enrollment_id']}-{course_slug}/{tutorial['order_index']:04d}-{tutorial['tutorial_id']}-{slug(tutorial['title'])}.%(ext)s",
                "status": "pending",
            })
    return manifest


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
