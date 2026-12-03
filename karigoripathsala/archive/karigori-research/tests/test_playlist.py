import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import playlist as playlist_module
import video_extractor as video_extractor_module
from playlist import build_playlist

COURSE = {
    "title": "Example Course",
    "sections": [{"title": "S1", "contents": [
        {"slug": "v1", "title": "Video 1", "type": "video"},
        {"slug": "p1", "title": "PDF 1", "type": "pdf"},
        {"slug": "v2", "title": "Video 2", "type": "video"},
        {"slug": "v3", "title": "Broken", "type": "video"},
    ]}],
}

LESSONS = {
    "v1": {"title": "Video 1", "video": {"source": "youtube",
           "link": "https://www.youtube.com/watch?v=NhhwoTlhAa0", "embedded": None}},
    "v2": {"title": "Video 2", "video": {"source": "youtube",
           "link": "Gp0yEd5XKSc", "embedded": None}},
}


def fake_api_get(session, path):
    if path.startswith("courses/"):
        return COURSE
    slug = path.split("/", 1)[1]
    if slug == "v3":
        raise RuntimeError("403 Not subscribed")
    return LESSONS[slug]


class TestPlaylist(unittest.TestCase):
    def setUp(self):
        self._orig = (playlist_module.api_get, video_extractor_module.api_get)
        playlist_module.api_get = fake_api_get
        video_extractor_module.api_get = fake_api_get

    def tearDown(self):
        playlist_module.api_get, video_extractor_module.api_get = self._orig

    def test_playlist_order_titles_and_skips(self):
        result = build_playlist(
            None, "https://www.karigoripathsala.com/my-courses/c1")
        self.assertEqual([e["id"] for e in result["entries"]],
                         ["NhhwoTlhAa0", "Gp0yEd5XKSc"])
        self.assertEqual(result["entries"][0]["title"], "Video 1")
        self.assertEqual(result["entries"][0]["playlist_index"], 1)
        reasons = {s["slug"]: s["reason"] for s in result["skipped"]}
        self.assertIn("non-video", reasons["p1"])
        self.assertIn("fetch failed", reasons["v3"])


if __name__ == "__main__":
    unittest.main()
