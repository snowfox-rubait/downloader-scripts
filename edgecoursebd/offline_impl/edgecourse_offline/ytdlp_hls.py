"""Pinned yt-dlp HlsFD integration boundary.

Key material is supplied through a runtime JobKeyCache object held by the
downloader instance. Secrets are not placed in serializable info dictionaries.
For AES-128 fragments, the wrapper populates decrypt_info["KEY"] from the
job-scoped cache before the parent decryptor runs. If the cache cannot supply
a valid key, it raises VidInfraKeyCacheMiss and never delegates to the parent
decryptor, so FragmentFD's ordinary key-fetch path cannot trigger for VidInfra
KMS URLs. This module does not implement live KMS signing or retrieval.
"""
from __future__ import annotations

from .compat import check_ytdlp_compatibility
from .hls import JobKeyCache
from .vidinfra import validate_aes128_key


class VidInfraKeyCacheMiss(RuntimeError):
    """Raised when the job-scoped runtime cache cannot supply a VidInfra key."""


def wrap_decrypter(super_decrypt, key_cache: JobKeyCache, job_id: str):
    def decrypt_fragment(fragment, frag_content):
        if frag_content is None:
            return super_decrypt(fragment, frag_content)
        decrypt_info = fragment.get("decrypt_info") or {}
        if decrypt_info.get("METHOD") == "AES-128":
            key_uri = decrypt_info.get("URI")
            if not key_uri:
                raise VidInfraKeyCacheMiss("AES-128 fragment missing key URI")
            try:
                key = key_cache.get(job_id, key_uri)
                validate_aes128_key(key)
            except Exception as exc:
                raise VidInfraKeyCacheMiss("job-scoped key cache miss") from exc
            decrypt_info["KEY"] = key._bytes()
            fragment["decrypt_info"] = decrypt_info
        return super_decrypt(fragment, frag_content)

    return decrypt_fragment


def make_vidinfra_hls_fd_class(key_cache: JobKeyCache, job_id: str):
    check_ytdlp_compatibility()
    from yt_dlp.downloader.hls import HlsFD

    class VidInfraHlsFD(HlsFD):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._vidinfra_key_cache = key_cache
            self._vidinfra_job_id = job_id

        def decrypter(self, info_dict):
            return wrap_decrypter(super().decrypter(info_dict), self._vidinfra_key_cache, self._vidinfra_job_id)

    return VidInfraHlsFD
