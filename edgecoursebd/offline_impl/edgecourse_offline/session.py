"""Trusted session-provider boundary.

Cookie Master/session acquisition supplies authenticated session evidence only.
It must not import or call VidInfra signing/KMS logic. The enrollment issuer
obtains evidence from a trusted provider injected by the composition root;
callers of the issuer cannot supply evidence directly.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SessionEvidence:
    session_binding: str
    enrollment_ids: frozenset[int]
    lesson_loaded: bool
    provider_host: str | None
    course_title: str | None = None
    lesson_title: str | None = None


class TrustedSessionProvider(Protocol):
    def evidence_for(self, enrollment_id: int, tutorial_id: int) -> SessionEvidence:
        ...


class CookieMasterSessionProvider:
    """Placeholder for Cookie Master-backed session acquisition.

    Offline phases do not acquire live sessions through this class.
    """

    def evidence_for(self, enrollment_id: int, tutorial_id: int) -> SessionEvidence:
        raise NotImplementedError("live session acquisition is not part of offline phases")
