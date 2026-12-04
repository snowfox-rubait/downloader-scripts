import unittest
from pathlib import Path

from edgecourse_offline.compat import CompatibilityError
from edgecourse_offline.hls import JobKeyCache
from edgecourse_offline.resolver import TutorialRecord
from edgecourse_offline.routing import ProviderRouter
from edgecourse_offline.security import SecretBytes
from edgecourse_offline.vidinfra import MockKeyProvider
from edgecourse_offline.ytdlp_hls import VidInfraKeyCacheMiss, wrap_decrypter

ROOT = Path(__file__).resolve().parents[1]
KMS_URI = "https://kms.vidinfra.com/v1/keys"


class FailingProvider:
    def get_key(self, key_uri):
        raise KeyError("missing")


class BadLengthProvider:
    def get_key(self, key_uri):
        return SecretBytes(b"short")


class Phase5KeyGuardTests(unittest.TestCase):
    def test_every_aes_fragment_gets_cache_key_before_parent(self):
        calls = []
        def parent(fragment, content):
            calls.append(fragment["decrypt_info"].get("KEY"))
            if not fragment["decrypt_info"].get("KEY"):
                raise AssertionError("parent would fetch key")
            return content
        provider = MockKeyProvider()
        decrypt = wrap_decrypter(parent, JobKeyCache(provider), "job-a")
        for seq in range(3):
            fragment = {"media_sequence": seq, "decrypt_info": {"METHOD": "AES-128", "URI": KMS_URI}}
            self.assertEqual(decrypt(fragment, b"data"), b"data")
            self.assertEqual(fragment["decrypt_info"]["KEY"], b"0123456789abcdef")
        self.assertEqual(provider.calls, 1)
        self.assertEqual(calls, [b"0123456789abcdef"] * 3)

    def test_cache_miss_fails_closed_without_parent_or_network(self):
        parent_calls = []
        network_calls = []
        def parent(fragment, content):
            parent_calls.append(fragment)
            network_calls.append(fragment["decrypt_info"].get("URI"))
            return content
        decrypt = wrap_decrypter(parent, JobKeyCache(FailingProvider()), "job-a")
        fragment = {"media_sequence": 0, "decrypt_info": {"METHOD": "AES-128", "URI": KMS_URI}}
        with self.assertRaises(VidInfraKeyCacheMiss):
            decrypt(fragment, b"data")
        self.assertEqual(parent_calls, [])
        self.assertEqual(network_calls, [])
        self.assertNotIn("KEY", fragment["decrypt_info"])

    def test_none_fragment_delegates_without_cache_lookup(self):
        decrypt = wrap_decrypter(lambda f, c: c, JobKeyCache(FailingProvider()), "job-a")
        fragment = {"media_sequence": 0, "decrypt_info": {"METHOD": "AES-128", "URI": KMS_URI}}
        self.assertIsNone(decrypt(fragment, None))
        self.assertNotIn("KEY", fragment["decrypt_info"])

    def test_invalid_cached_key_fails_closed(self):
        decrypt = wrap_decrypter(lambda f, c: c, JobKeyCache(BadLengthProvider()), "job-a")
        fragment = {"media_sequence": 0, "decrypt_info": {"METHOD": "AES-128", "URI": KMS_URI}}
        with self.assertRaises(VidInfraKeyCacheMiss):
            decrypt(fragment, b"data")

    def test_no_stock_or_unsigned_fallback(self):
        source = (ROOT / "edgecourse_offline" / "ytdlp_hls.py").read_text()
        self.assertIn("VidInfraKeyCacheMiss", source)
        self.assertNotIn("urlopen", source)
        self.assertNotIn("hls_aes", source)
        tut = TutorialRecord(152, 40659, 0, (152,), "video", True, "vidinfra", "https://player.vidinfra.com/x/default/x", ("video_link",))
        with self.assertRaises(CompatibilityError):
            ProviderRouter(ytdlp_version="0.0.0").route(tut)


if __name__ == "__main__":
    unittest.main()
