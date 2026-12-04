import json
import types
import unittest

from edgecourse_offline.compat import PINNED_YTDLP_VERSION, check_ytdlp_compatibility
from edgecourse_offline.hls import JobKeyCache
from edgecourse_offline.vidinfra import MockKeyProvider
from edgecourse_offline.ytdlp_hls import VidInfraKeyCacheMiss, make_vidinfra_hls_fd_class


class FailingProvider:
    def get_key(self, key_uri):
        raise KeyError("missing")


class Phase5YtdlpCompatTests(unittest.TestCase):
    def test_pinned_hlsfd_receives_key_without_info_dict_secret(self):
        try:
            import yt_dlp
        except Exception:
            self.skipTest("yt-dlp not installed in this environment")
        if yt_dlp.version.__version__ != PINNED_YTDLP_VERSION:
            self.skipTest("pinned yt-dlp version not installed in this environment")
        check_ytdlp_compatibility()
        provider = MockKeyProvider()
        cache = JobKeyCache(provider)
        cls = make_vidinfra_hls_fd_class(cache, "job-a")
        ydl = yt_dlp.YoutubeDL({"test": True, "quiet": True, "no_warnings": True})
        fd = cls(ydl, {"test": True})
        info_dict = {"id": "40659", "url": "https://cdn.example/480p/media.m3u8"}
        before = json.dumps(info_dict, sort_keys=True)
        decrypt = fd.decrypter(info_dict)
        fragment = {"media_sequence": 0, "decrypt_info": {"METHOD": "AES-128", "URI": "https://kms.vidinfra.com/v1/keys"}}
        out = decrypt(fragment, b"0123456789abcdef")
        self.assertEqual(out, b"0123456789abcdef")
        self.assertEqual(provider.calls, 1)
        self.assertEqual(json.dumps(info_dict, sort_keys=True), before)
        self.assertNotIn("hls_aes", info_dict)
        self.assertNotIn("0123456789abcdef", before)

    def test_cache_miss_never_triggers_parent_key_fetch(self):
        try:
            import yt_dlp
        except Exception:
            self.skipTest("yt-dlp not installed in this environment")
        if yt_dlp.version.__version__ != PINNED_YTDLP_VERSION:
            self.skipTest("pinned yt-dlp version not installed in this environment")
        cls = make_vidinfra_hls_fd_class(JobKeyCache(FailingProvider()), "job-a")
        ydl = yt_dlp.YoutubeDL({"test": True, "quiet": True, "no_warnings": True})
        network_calls = []
        def forbidden_urlopen(*args, **kwargs):
            network_calls.append(args)
            raise AssertionError("ordinary key fetch attempted")
        ydl.urlopen = forbidden_urlopen
        fd = cls(ydl, {"test": True})
        decrypt = fd.decrypter({"id": "40659", "url": "https://cdn.example/480p/media.m3u8"})
        fragment = {"media_sequence": 0, "decrypt_info": {"METHOD": "AES-128", "URI": "https://kms.vidinfra.com/v1/keys"}}
        with self.assertRaises(VidInfraKeyCacheMiss):
            decrypt(fragment, b"0123456789abcdef")
        self.assertEqual(network_calls, [])
        self.assertNotIn("KEY", fragment["decrypt_info"])


if __name__ == "__main__":
    unittest.main()
