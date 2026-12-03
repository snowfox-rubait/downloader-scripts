"""Session handling for Karigori Pathsala research scripts.

Verified API auth (2026-12-03): the Nuxt frontend stores its API
token in a cookie named "token" (7-day, secure) and sends it as
`Authorization: Bearer <token>` to https://api.karigoripathsala.com/api/.
A Netscape cookies.txt exported from a logged-in browser therefore
carries the token; this module reads it from the cookie jar and
never logs its value. Unauthenticated content requests return
403 "Not subscribed".
"""
from __future__ import annotations

import os
from http.cookiejar import MozillaCookieJar
from urllib.parse import unquote

import requests

BASE_URL = "https://www.karigoripathsala.com"
API_BASE = "https://api.karigoripathsala.com/api/"
LOGIN_PATH = "/auth/login"
TOKEN_COOKIE = "token"


class SessionExpired(RuntimeError):
    """Raised when the API rejects the session (401/403) or the site
    bounces us to the login page."""


def build_session(cookies_path: str | None = None) -> requests.Session:
    session = requests.Session()
    session.headers.update({
        "User-Agent": "karigori-research/0.1 (+yt-dlp extractor research)",
        "Accept": "application/json",
    })
    path = cookies_path or os.environ.get("KARIGORI_COOKIES")
    if path:
        jar = MozillaCookieJar(path)
        jar.load(ignore_discard=True, ignore_expires=True)
        session.cookies = jar
        token = extract_token(jar)
        if token:
            session.headers["Authorization"] = f"Bearer {token}"
    return session


def extract_token(jar) -> str | None:
    for cookie in jar:
        if cookie.name == TOKEN_COOKIE and "karigoripathsala.com" in cookie.domain:
            # Browser exports percent-encode the Sanctum-style "|" separator
            # as %7C; the API expects the decoded token in the Bearer header.
            return unquote(cookie.value)
    return None


def fetch(session: requests.Session, url: str) -> requests.Response:
    resp = session.get(url, timeout=30)
    if resp.status_code in (401, 403):
        raise SessionExpired(
            f"API rejected the session ({resp.status_code}); cookies/token "
            "are missing or expired. Re-export cookies from a logged-in browser."
        )
    resp.raise_for_status()
    if LOGIN_PATH in resp.url:
        raise SessionExpired(
            "Redirected to login; session cookies are missing or expired. "
            "Re-export cookies from a logged-in browser session."
        )
    return resp


def api_get(session: requests.Session, path: str) -> dict:
    resp = fetch(session, API_BASE + path.lstrip("/"))
    return resp.json()
