import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

try:
    from yt_dlp.extractor.youtube import YoutubeIE
    from yt_dlp_plugins.extractor.karigoripathsala import KarigoriPathsalaIE
except ImportError:
    raise unittest.SkipTest("yt-dlp not installed in this environment")

LESSON_URL = ("https://www.karigoripathsala.com/my-courses/course-a/lesson-1")
FIXTURE_LESSON = {
    "title": "Lesson One",
    "video": {"source": "youtube",
              "link": "https://www.youtube.com/watch?v=NhhwoTlhAa0",
              "embedded": None},
}


class TestDelegation(unittest.TestCase):
    def test_url_matching(self):
        self.assertTrue(KarigoriPathsalaIE.suitable(LESSON_URL))

    def test_transparent_result_delegates_to_youtube(self):
        from yt_dlp import YoutubeDL
        ie = KarigoriPathsalaIE()
        ie.set_downloader(YoutubeDL({"quiet": True, "simulate": True, "no_warnings": True}))
        ie._get_cookies = lambda url: []
        ie._download_webpage = lambda url, video_id, **kwargs: json.dumps({"data": FIXTURE_LESSON})
        result = ie._real_extract(LESSON_URL)
        self.assertEqual(result["_type"], "url_transparent")
        self.assertEqual(result["ie_key"], "Youtube")
        self.assertEqual(result["id"], "NhhwoTlhAa0")
        self.assertTrue(YoutubeIE.suitable(result["url"]))


if __name__ == "__main__":
    unittest.main()
