"""yt-dlp compatibility gate.

Compatibility failure stops the VidInfra path. There is no silent fallback to
stock HLS downloading.
"""
from __future__ import annotations

PINNED_YTDLP_VERSION = "2026.11.23"


class CompatibilityError(RuntimeError):
    pass


def check_ytdlp_compatibility(version: str | None = None, hls_fd=None, fragment_fd=None) -> None:
    if version is None:
        try:
            import yt_dlp
            version = yt_dlp.version.__version__
            from yt_dlp.downloader.hls import HlsFD as hls_fd
            from yt_dlp.downloader.fragment import FragmentFD as fragment_fd
        except Exception as exc:
            raise CompatibilityError("yt-dlp is unavailable") from exc
    if version != PINNED_YTDLP_VERSION:
        raise CompatibilityError(f"yt-dlp version mismatch: expected {PINNED_YTDLP_VERSION}")
    if hls_fd is not None and getattr(hls_fd, "FD_NAME", None) != "hlsnative":
        raise CompatibilityError("HlsFD boundary mismatch")
    if fragment_fd is not None:
        for attr in ["decrypter", "_prepare_url"]:
            if not hasattr(fragment_fd, attr):
                raise CompatibilityError(f"FragmentFD boundary mismatch: {attr}")
