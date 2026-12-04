import json
import unittest

from edgecourse_offline.resolver import resolve_course_html


class Phase1ResolverTests(unittest.TestCase):
    def test_order_provider_and_path(self):
        course = {"id": 152, "sections": [{"id": 10, "modules": [{"id": 20, "tutorials": [
            {"id": 1, "indicator": "video", "is_demo": True, "video_link": "https://youtube.com/watch?v=x"},
            {"id": 2, "indicator": "video", "is_demo": False, "video_link": "https://player.vidinfra.com/a/default/a"},
        ]}]}]}
        flight = "0:" + json.dumps({"data": course})
        html = f'<script>self.__next_f.push([1,{json.dumps(flight)}])</script>'
        rec = resolve_course_html(html, 152)
        self.assertEqual([t.tutorial_id for t in rec.tutorials], [1, 2])
        self.assertEqual(rec.tutorials[1].provider_kind, "vidinfra")
        self.assertIn(20, rec.tutorials[1].path_ids)


if __name__ == "__main__":
    unittest.main()
