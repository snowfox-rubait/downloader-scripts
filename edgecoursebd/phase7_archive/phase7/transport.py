"""Phase 7 HTTP transport with redirect/retry/one-shot controls."""
from __future__ import annotations

import urllib.error
import urllib.request
from dataclasses import dataclass


class RedirectRefused(RuntimeError):
    pass


class OneRequestLimitExceeded(RuntimeError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RedirectRefused("redirect refused")


def _opener():
    return urllib.request.build_opener(_NoRedirect)


def fetch_text(url: str, timeout: float = 20.0) -> str:
    request = urllib.request.Request(url, method="GET")
    with _opener().open(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"metadata fetch status {response.status}")
        return response.read().decode("utf-8", "ignore")


@dataclass(frozen=True)
class KmsResult:
    request_count: int
    http_status: int | None
    response_validation_ok: bool
    key_length_ok: bool
    failure: str | None = None


class OneShotKmsTransport:
    """Transport boundary enforcing exactly one KMS request."""

    def __init__(self, opener=None, timeout: float = 20.0):
        self._opener = opener or _opener()
        self._timeout = timeout
        self.request_count = 0

    def get_key(self, url: str, headers: dict[str, str]) -> KmsResult:
        if self.request_count >= 1:
            raise OneRequestLimitExceeded("one KMS request limit exceeded")
        self.request_count += 1
        request = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                status = response.status
                body = bytearray(response.read())
                try:
                    key_length_ok = len(body) == 16
                    return KmsResult(self.request_count, status, status == 200 and key_length_ok, key_length_ok)
                finally:
                    for i in range(len(body)):
                        body[i] = 0
        except urllib.error.HTTPError as exc:
            return KmsResult(self.request_count, exc.code, False, False, "http_error")
        except RedirectRefused:
            return KmsResult(self.request_count, None, False, False, "redirect_refused")
        except Exception:
            return KmsResult(self.request_count, None, False, False, "transport_error")
