import threading
import unittest

from edgecourse_offline.hls import JobKeyCache, MockHlsIntegration
from edgecourse_offline.security import SecretBytes
from edgecourse_offline.vidinfra import MockKeyProvider


class BlockingProvider:
    def __init__(self):
        self.calls = 0
        self.started = threading.Event()
        self.release = threading.Event()

    def get_key(self, key_uri):
        self.calls += 1
        if self.calls == 1:
            self.started.set()
            self.release.wait(5)
            return SecretBytes(b"AAAAAAAAAAAAAAAA")
        return SecretBytes(b"BBBBBBBBBBBBBBBB")


class Phase5MockHlsTests(unittest.TestCase):
    def test_cross_job_isolation_stale_invalidation_single_flight(self):
        provider = MockKeyProvider()
        cache = JobKeyCache(provider)
        uri = 'https://kms.vidinfra.com/v1/keys'
        k1 = cache.get('job-a', uri)
        k2 = cache.get('job-b', uri)
        self.assertEqual(provider.calls, 2)
        self.assertIsNot(k1, k2)
        cache.invalidate('job-a', uri)
        cache.get('job-a', uri)
        self.assertEqual(provider.calls, 3)
        threads = [threading.Thread(target=cache.get, args=('job-c', uri)) for _ in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(provider.calls, 4)
        out = MockHlsIntegration(cache).process_media_playlist('job-a', '#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="https://kms.vidinfra.com/v1/keys?content_id=abc"\nseg.ts')
        self.assertEqual(out, b'mock-plaintext')

    def test_invalidate_during_inflight_fetch_discards_stale_key(self):
        provider = BlockingProvider()
        cache = JobKeyCache(provider)
        uri = 'https://kms.vidinfra.com/v1/keys'
        result = {}
        thread = threading.Thread(target=lambda: result.__setitem__('key', cache.get('job-a', uri)))
        thread.start()
        self.assertTrue(provider.started.wait(5))
        cache.invalidate('job-a', uri)
        provider.release.set()
        thread.join(5)
        self.assertFalse(thread.is_alive())
        # The in-flight result predates invalidation: it must not be served
        # or cached; the caller refetches and gets the post-invalidation key.
        self.assertEqual(result['key']._bytes(), b"BBBBBBBBBBBBBBBB")
        self.assertEqual(provider.calls, 2)
        self.assertEqual(cache.get('job-a', uri)._bytes(), b"BBBBBBBBBBBBBBBB")
        self.assertEqual(provider.calls, 2)


if __name__ == "__main__":
    unittest.main()
