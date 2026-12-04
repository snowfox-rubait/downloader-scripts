"""Phase 7 live VidInfra signer, isolated from closed Phase 1-6 code."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
import urllib.parse

from edgecourse_offline.security import SecretBytes, SecretText


class SignerError(ValueError):
    pass


def validate_kms_url(url: str) -> urllib.parse.SplitResult:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname != "kms.vidinfra.com" or parts.path != "/v1/keys":
        raise SignerError("KMS URL host/path validation failed")
    query = urllib.parse.parse_qs(parts.query, keep_blank_values=True)
    if set(query) != {"content_id"} or len(query["content_id"]) != 1 or not query["content_id"][0]:
        raise SignerError("KMS URL query validation failed")
    return parts


class Phase7KmsSigner:
    """Implements the existing KmsSigner protocol for the single Phase 7 request."""

    def __init__(self, cfg_key: SecretText, clock=time.time, nonce_factory=None):
        self._cfg_key = cfg_key
        self._clock = clock
        self._nonce_factory = nonce_factory or (lambda: secrets.token_hex(12))

    def sign(self, method: str, url: str) -> dict[str, str]:
        if method != "GET":
            raise SignerError("Phase 7 signer allows GET only")
        parts = validate_kms_url(url)
        timestamp = str(int(self._clock()))
        nonce = self._nonce_factory()
        if len(nonce) != 24:
            raise SignerError("nonce length validation failed")
        secret = SecretBytes(self._cfg_key._text().strip()[::-1].encode("utf-8"))
        try:
            message = f"GET|{parts.path}|{parts.query}|{timestamp}|{nonce}".encode("utf-8")
            signature = hmac.new(secret._bytes(), message, hashlib.sha256).hexdigest()
        finally:
            secret.clear()
        return {
            "X-Auth-Signature": signature,
            "X-Auth-Timestamp": timestamp,
            "X-Auth-Nonce": nonce,
        }
