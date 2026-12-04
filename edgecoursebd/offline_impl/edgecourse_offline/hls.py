"""Mocked HLS integration with job-scoped key caching."""
from __future__ import annotations

import threading

from .security import SecretBytes
from .vidinfra import KeyProvider, parse_media_playlist, validate_aes128_key


class JobKeyCache:
    """Thread-safe, job-scoped, single-flight, invalidatable key cache."""

    def __init__(self, provider: KeyProvider):
        self._provider = provider
        self._lock = threading.Lock()
        self._entries: dict[tuple[str, str], SecretBytes] = {}
        self._inflight: dict[tuple[str, str], threading.Event] = {}
        # Bumped on invalidation so a fetch that started before invalidation
        # cannot resurrect the stale key when it completes.
        self._generations: dict[tuple[str, str], int] = {}

    def get(self, job_id: str, key_uri: str) -> SecretBytes:
        cache_key = (job_id, key_uri)
        while True:
            while True:
                with self._lock:
                    if cache_key in self._entries:
                        return self._entries[cache_key]
                    event = self._inflight.get(cache_key)
                    if event is None:
                        event = threading.Event()
                        self._inflight[cache_key] = event
                        generation = self._generations.get(cache_key, 0)
                        break
                event.wait()
            try:
                key = self._provider.get_key(key_uri)
                validate_aes128_key(key)
                with self._lock:
                    stale = self._generations.get(cache_key, 0) != generation
                    if not stale:
                        self._entries[cache_key] = key
                if stale:
                    key.clear()
                    continue
                return key
            finally:
                with self._lock:
                    self._inflight.pop(cache_key, None)
                event.set()

    def invalidate(self, job_id: str, key_uri: str | None = None) -> None:
        with self._lock:
            keys = [
                k for k in set(self._entries) | set(self._inflight)
                if k[0] == job_id and (key_uri is None or k[1] == key_uri)
            ]
            for k in keys:
                self._generations[k] = self._generations.get(k, 0) + 1
                entry = self._entries.pop(k, None)
                if entry is not None:
                    entry.clear()


class MockHlsIntegration:
    def __init__(self, cache: JobKeyCache):
        self._cache = cache

    def process_media_playlist(self, job_id: str, playlist_text: str) -> bytes:
        media = parse_media_playlist(playlist_text)
        if media.key_method != "AES-128" or not media.key_uri_shape:
            raise ValueError("mock HLS playlist requires AES-128 key")
        key = self._cache.get(job_id, media.key_uri_shape)
        validate_aes128_key(key)
        return b"mock-plaintext"
