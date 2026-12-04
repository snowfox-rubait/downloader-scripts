"""VidInfra player/playlist parsing and mock-only key interfaces.

Live signing and live KMS requests are intentionally not implemented here.
"""
from __future__ import annotations

import json
import re
import urllib.parse
from dataclasses import dataclass
from typing import Protocol

from .security import SecretBytes, SecretText


class AuthorizationRequired(RuntimeError):
    pass


@dataclass
class PlayerConfig:
    key: SecretText
    hls_url_shape: str | None

    def __repr__(self) -> str:
        return f"PlayerConfig(key={self.key!r}, hls_url_shape={self.hls_url_shape!r})"


@dataclass(frozen=True)
class PlaylistVariant:
    resolution: str | None
    uri: str


@dataclass(frozen=True)
class MediaPlaylist:
    key_method: str | None
    key_uri_shape: str | None
    segment_count: int


def _shape_url(url: str) -> str:
    p = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((p.scheme, p.netloc, p.path, "", ""))


def parse_player_config(html: str) -> PlayerConfig:
    decoder = json.JSONDecoder()
    key = None
    hls_url = None
    for m in re.finditer(r"\{", html):
        snippet = html[m.start():m.start() + 120]
        if not any(x in snippet for x in ['"video"', '"player"', '"hls_url"', '"cfg"']):
            continue
        try:
            obj, _ = decoder.raw_decode(html[m.start():])
        except Exception:
            continue
        def walk(node, parent_key=None):
            nonlocal key, hls_url
            if isinstance(node, dict):
                for k, v in node.items():
                    # The playback credential is cfg.key specifically. Any
                    # other "key" field is not a substitute: accepting one
                    # would mask player-contract drift (missing/renamed cfg).
                    if k == "key" and parent_key == "cfg" and isinstance(v, str) and v:
                        key = v
                    if k == "hls_url" and isinstance(v, str) and v:
                        hls_url = v
                    walk(v, k)
            elif isinstance(node, list):
                for v in node[:5]:
                    walk(v, parent_key)
        walk(obj)
    if not key:
        raise ValueError("player config key missing")
    return PlayerConfig(SecretText(key), _shape_url(hls_url) if hls_url else None)


def parse_master_playlist(text: str) -> tuple[PlaylistVariant, ...]:
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    variants = []
    for i, ln in enumerate(lines):
        if ln.startswith("#EXT-X-STREAM-INF") and i + 1 < len(lines):
            m = re.search(r"RESOLUTION=([^,]+)", ln)
            variants.append(PlaylistVariant(m.group(1) if m else None, lines[i + 1]))
    return tuple(variants)


def parse_media_playlist(text: str) -> MediaPlaylist:
    key_method = None
    key_uri_shape = None
    segments = 0
    for ln in text.splitlines():
        s = ln.strip()
        if s.startswith("#EXT-X-KEY"):
            m = re.search(r"METHOD=([^,]+)", s)
            key_method = m.group(1) if m else None
            m = re.search(r'URI="([^"]+)"', s)
            key_uri_shape = _shape_url(m.group(1)) if m else None
        elif s and not s.startswith("#"):
            segments += 1
    return MediaPlaylist(key_method, key_uri_shape, segments)


class KmsSigner(Protocol):
    def sign(self, method: str, url: str) -> dict[str, str]:
        ...


class MockKmsSigner:
    """Test-only signer. Does not implement the live VidInfra signing scheme."""

    def sign(self, method: str, url: str) -> dict[str, str]:
        return {"X-Mock-Auth": "mock"}


class LiveKmsSigner:
    def sign(self, method: str, url: str) -> dict[str, str]:
        raise AuthorizationRequired("live KMS signing is not authorized in offline phases")


class KeyProvider(Protocol):
    def get_key(self, key_uri: str) -> SecretBytes:
        ...


class MockKeyProvider:
    def __init__(self, key: bytes = b"0123456789abcdef"):
        self._key = key
        self.calls = 0

    def get_key(self, key_uri: str) -> SecretBytes:
        self.calls += 1
        return SecretBytes(self._key)


def validate_aes128_key(key: SecretBytes) -> None:
    # A cleared SecretBytes keeps its length; reject it explicitly.
    if len(key) != 16 or not key:
        raise ValueError("invalid AES-128 key length")
