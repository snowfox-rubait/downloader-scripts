import json
import unittest
from pathlib import Path

from edgecourse_offline.resolver import duplicate_tutorial_ids, resolve_course_html

FIXTURE = Path(__file__).parent / "fixtures" / "sanitized_rsc_fixtures.json"


def build_html(course_id, selected):
    selected = sorted(selected, key=lambda t: t["order_index"])
    sections = {}
    order = []
    for t in selected:
        path = t["path_ids"]
        section_id = path[1] if len(path) > 1 else course_id
        module_id = path[2] if len(path) > 2 else section_id
        if section_id not in sections:
            sections[section_id] = {"id": section_id, "modules": {}}
            order.append(section_id)
        modules = sections[section_id]["modules"]
        if module_id not in modules:
            modules[module_id] = {"id": module_id, "tutorials": []}
        obj = {"id": t["tutorial_id"], "indicator": t["indicator"], "is_demo": t["is_demo"]}
        if t["indicator"] == "video":
            obj["video_link"] = t["video_link_shape"]
        elif t["indicator"] == "pdf":
            obj["pdf_link"] = "https://example.invalid/{id}"
        elif t["indicator"] == "exam":
            obj["exam_link"] = "https://example.invalid/{id}"
        elif t["indicator"] == "redirect":
            obj["redirect_link"] = "https://example.invalid/{id}"
        else:
            obj["class_link"] = "https://example.invalid/{id}"
        modules[module_id]["tutorials"].append(obj)
    course = {"id": course_id, "sections": []}
    for sid in order:
        sec = sections[sid]
        course["sections"].append({"id": sid, "modules": list(sec["modules"].values())})
    flight = "0:" + json.dumps({"data": course})
    return f'<script>self.__next_f.push([1,{json.dumps(flight)}])</script>'


class Phase1RealFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(FIXTURE.read_text())

    def test_real_fixtures_mixed_providers_types_order_no_duplicates(self):
        providers = set()
        indicators = set()
        for cid, payload in self.data.items():
            rec = resolve_course_html(build_html(int(cid), payload["selected"]), int(cid))
            expected = sorted(payload["selected"], key=lambda t: t["order_index"])
            self.assertEqual([t.tutorial_id for t in rec.tutorials], [t["tutorial_id"] for t in expected])
            self.assertEqual(duplicate_tutorial_ids(rec), ())
            providers.update(t.provider_kind for t in rec.tutorials)
            indicators.update(t.indicator for t in rec.tutorials)
        self.assertTrue({"vidinfra", "youtube", "vimeo"}.issubset(providers))
        self.assertTrue({"video", "exam", "pdf", "redirect"}.issubset(indicators))

    def test_duplicate_handling_detects_duplicate_ids(self):
        payload = self.data["152"]
        selected = list(payload["selected"][:3]) + [payload["selected"][0]]
        rec = resolve_course_html(build_html(152, selected), 152)
        self.assertEqual(duplicate_tutorial_ids(rec), (payload["selected"][0]["tutorial_id"],))


if __name__ == "__main__":
    unittest.main()
