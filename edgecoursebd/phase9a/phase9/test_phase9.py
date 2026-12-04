import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "offline_impl"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from catalog import EnrollmentRecord, SavedHtmlProvider, StaticEnrollmentCatalogProvider, build_catalog, build_manifest, classify, slug
from edgecourse_offline.resolver import resolve_course_html


def html_for(course):
    flight = json.dumps(course)
    return f'<script>self.__next_f.push([1,{json.dumps(flight)}])</script>'


def sample_course():
    return {"id": 2, "name": "Course / A", "sections": [{"id": 3, "name": "Section ../One", "modules": [{"id": 4, "name": "Module", "tutorials": [
        {"id": 10, "name": "Intro ../evil", "indicator": "video", "is_demo": False, "video_link": "https://www.youtube.com/watch?v=x"},
        {"id": 11, "name": "Blocked", "indicator": "video", "is_demo": False, "video_link": "https://player.vidinfra.com/00000000-0000-4000-8000-000000000000/default/00000000-0000-4000-8000-000000000000"},
        {"id": 12, "name": "Slides", "indicator": "pdf", "is_demo": False, "pdf_link": "https://example.com/slides.pdf"},
    ]}]}]}


class Phase9ATests(unittest.TestCase):
    def test_catalog_matches_resolver_and_redacts_vidinfra(self):
        html = html_for(sample_course())
        provider = StaticEnrollmentCatalogProvider((EnrollmentRecord(1, "Course A", 2, "verified", "test"),))
        class MemoryHtml:
            def get_course_html(self, public_course_id): return html
        catalog = build_catalog(provider, MemoryHtml())
        tutorials = catalog["courses"][0]["tutorials"]
        resolved = resolve_course_html(html, 2)
        self.assertEqual([t["tutorial_id"] for t in tutorials], [t.tutorial_id for t in resolved.tutorials])
        self.assertEqual([t["provider_kind"] for t in tutorials], [t.provider_kind for t in resolved.tutorials])
        self.assertEqual(tutorials[1]["eligibility"], "blocked_unresolved_kms_auth")
        self.assertNotIn("player.vidinfra.com", json.dumps(catalog))
        manifest = build_manifest(catalog)
        self.assertEqual(len(manifest), 1)
        self.assertNotIn("..", manifest[0]["output"])
        self.assertEqual(len(manifest[0]["idempotency_key"]), 64)

    def test_missing_mismatched_duplicate_and_missing_metadata_fail_closed(self):
        class MemoryHtml:
            def get_course_html(self, public_course_id): return html_for(sample_course())
        missing = build_catalog(StaticEnrollmentCatalogProvider((EnrollmentRecord(1, "Missing", None),)), MemoryHtml())
        self.assertEqual(len(missing["courses"][0]["tutorials"]), 0)
        mismatched = build_catalog(StaticEnrollmentCatalogProvider((EnrollmentRecord(1, "Course A", 2, "mapping_unverified", "test"),)), MemoryHtml())
        self.assertTrue(all(t["eligibility"] == "mapping_unverified" for t in mismatched["courses"][0]["tutorials"]))
        self.assertEqual(build_manifest(mismatched), [])
        duplicate_course = sample_course()
        duplicate_course["sections"][0]["modules"][0]["tutorials"].append({"id": 10, "indicator": "video", "is_demo": False, "video_link": "https://vimeo.com/1"})
        class DuplicateHtml:
            def get_course_html(self, public_course_id): return html_for(duplicate_course)
        duplicate = build_catalog(StaticEnrollmentCatalogProvider((EnrollmentRecord(1, "Course A", 2, "verified", "test"),)), DuplicateHtml())
        self.assertEqual(build_manifest(duplicate), [])
        missing_title = duplicate["courses"][0]["tutorials"][-1]
        self.assertEqual(missing_title["title"], "lesson-10")

    def test_manifest_is_deterministic_plan_not_credential(self):
        class MemoryHtml:
            def get_course_html(self, public_course_id): return html_for(sample_course())
        provider = StaticEnrollmentCatalogProvider((EnrollmentRecord(1, "Course A", 2, "verified", "test"),))
        catalog = build_catalog(provider, MemoryHtml())
        first = build_manifest(catalog)
        second = build_manifest(catalog)
        self.assertEqual(first, second)
        self.assertTrue(first[0]["requires_fresh_proof"])
        serialized = json.dumps(first).lower()
        for forbidden in ("proof_id", "session_binding", "cookie", "token", "signature", "nonce"):
            self.assertNotIn(forbidden, serialized)

    def test_classifier_and_slug_fail_closed(self):
        self.assertEqual(classify("youtube", "video", "mapping_unverified")[0], "mapping_unverified")
        self.assertEqual(classify("other", "video", "verified")[0], "unsupported_provider")
        self.assertEqual(slug("../../etc/passwd"), "etc-passwd")


if __name__ == "__main__":
    unittest.main()
