import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from course_parser import flatten_contents, parse_course_url, video_items
from lesson_parser import detect_video_from_api, extract_youtube_id
from video_extractor import extract_lesson

COURSE = {
    "title": "Example Course",
    "sections": [
        {"title": "S1", "contents": [
            {"slug": "v1", "title": "Video 1", "type": "video"},
            {"slug": "p1", "title": "PDF 1", "type": "pdf"},
        ], "sections": [
            {"title": "S1a", "contents": [
                {"slug": "v2", "title": "Video 2", "type": "video"},
            ]},
        ]},
        {"title": "S2", "contents": [
            {"slug": "l1", "title": "Live 1", "type": "live"},
            {"slug": "v3", "title": "Video 3", "type": "video"},
        ]},
    ],
}

LESSON_YOUTUBE = {"title": "L1", "video": {
    "source": "youtube", "link": "https://www.youtube.com/watch?v=NhhwoTlhAa0",
    "embedded": None}}
LESSON_EMBEDDED = {"title": "L2", "video": {
    "source": "embedded", "link": None,
    "embedded": '<iframe src="https://www.youtube-nocookie.com/embed/Gp0yEd5XKSc"></iframe>'}}
LESSON_VIMEO = {"title": "L3", "video": {
    "source": "embedded", "link": None,
    "embedded": '<iframe src="https://player.vimeo.com/video/123456789"></iframe>'}}
LESSON_EMPTY = {"title": "L4", "video": {"source": "youtube", "link": None, "embedded": None}}


class TestCourseParser(unittest.TestCase):
    def test_parse_item_url(self):
        self.assertEqual(
            parse_course_url("https://www.karigoripathsala.com/my-courses/c1/i1"),
            ("c1", "i1"))

    def test_parse_course_url(self):
        self.assertEqual(
            parse_course_url("https://www.karigoripathsala.com/my-courses/c1"),
            ("c1", None))

    def test_flatten_order_and_sections(self):
        items = flatten_contents(COURSE)
        self.assertEqual([i["slug"] for i in items], ["v1", "p1", "v2", "l1", "v3"])
        self.assertEqual(items[2]["section_title"], "S1a")

    def test_video_items_filters_and_orders(self):
        entries = video_items(COURSE, "c1")
        self.assertEqual([e["slug"] for e in entries], ["v1", "v2", "v3"])
        self.assertEqual(entries[0]["url"],
                         "https://www.karigoripathsala.com/my-courses/c1/v1")
        self.assertEqual(entries[0]["playlist_index"], 1)


class TestLessonParser(unittest.TestCase):
    def test_youtube_source(self):
        video = detect_video_from_api(LESSON_YOUTUBE)
        self.assertEqual(video["id"], "NhhwoTlhAa0")
        self.assertEqual(video["ie_key"], "Youtube")

    def test_embedded_source(self):
        video = detect_video_from_api(LESSON_EMBEDDED)
        self.assertEqual(video["id"], "Gp0yEd5XKSc")

    def test_vimeo_defensive(self):
        video = detect_video_from_api(LESSON_VIMEO)
        self.assertEqual(video["provider"], "vimeo")
        self.assertEqual(video["ie_key"], "Vimeo")

    def test_missing_video(self):
        self.assertIsNone(detect_video_from_api(LESSON_EMPTY))
        self.assertIsNone(detect_video_from_api({}))

    def test_html_fallback(self):
        html = '<iframe src="https://www.youtube-nocookie.com/embed/9AFE-iWJiKM"></iframe>'
        self.assertEqual(extract_youtube_id(html), "9AFE-iWJiKM")

    def test_extract_lesson_html(self):
        result = extract_lesson(
            '<title>L</title><iframe src="https://www.youtube-nocookie.com/embed/Qooaywqd0bM"></iframe>',
            "https://www.karigoripathsala.com/my-courses/c/i")
        self.assertEqual(result["_type"], "url_transparent")
        self.assertEqual(result["ie_key"], "Youtube")


if __name__ == "__main__":
    unittest.main()
