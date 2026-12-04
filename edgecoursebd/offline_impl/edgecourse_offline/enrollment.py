"""Enrollment proof issuance and verification.

Proofs are internally authenticated with an issuer-held MAC key. Matching ID
fields alone are not trusted. Evidence is obtained by the issuer from a
trusted session provider; issuer callers cannot inject evidence.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from dataclasses import dataclass

from .resolver import TutorialRecord
from .session import TrustedSessionProvider


class ProofError(ValueError):
    pass


@dataclass(frozen=True)
class _ProofPayload:
    issuer_id: str
    enrollment_id: int
    public_course_id: int
    tutorial_id: int
    session_binding: str
    issued_at: int
    expires_at: int
    nonce: str


class EnrollmentProof:
    __slots__ = ("_payload", "_mac")

    def __init__(self, payload: _ProofPayload, mac: str):
        self._payload = payload
        self._mac = mac

    def __repr__(self) -> str:
        p = self._payload
        return f"EnrollmentProof(enrollment_id={p.enrollment_id}, public_course_id={p.public_course_id}, tutorial_id={p.tutorial_id}, expires_at={p.expires_at})"

    def __reduce__(self):
        raise ProofError("EnrollmentProof must not be serialized")

    @property
    def enrollment_id(self) -> int:
        return self._payload.enrollment_id

    @property
    def public_course_id(self) -> int:
        return self._payload.public_course_id

    @property
    def tutorial_id(self) -> int:
        return self._payload.tutorial_id


class EnrollmentProofIssuer:
    def __init__(self, session_provider: TrustedSessionProvider, issuer_id: str = "edgecourse-issuer", ttl_seconds: int = 600):
        self._session_provider = session_provider
        self.issuer_id = issuer_id
        self.ttl_seconds = ttl_seconds
        self.__key = secrets.token_bytes(32)

    def __mac(self, payload: _ProofPayload) -> str:
        msg = "|".join([
            payload.issuer_id,
            str(payload.enrollment_id),
            str(payload.public_course_id),
            str(payload.tutorial_id),
            payload.session_binding,
            str(payload.issued_at),
            str(payload.expires_at),
            payload.nonce,
        ]).encode("utf-8")
        return hmac.new(self.__key, msg, hashlib.sha256).hexdigest()

    def verify_mac(self, payload: _ProofPayload, mac: str) -> bool:
        return hmac.compare_digest(mac, self.__mac(payload))

    def issue(self, enrollment_id: int, tutorial: TutorialRecord, now: int | None = None) -> EnrollmentProof:
        evidence = self._session_provider.evidence_for(enrollment_id, tutorial.tutorial_id)
        if enrollment_id not in evidence.enrollment_ids:
            raise ProofError("enrollment ID is not in authenticated account list")
        if not evidence.lesson_loaded:
            raise ProofError("lesson was not loaded in authenticated session")
        expected_host = {"vidinfra": "player.vidinfra.com"}.get(tutorial.provider_kind)
        if expected_host and evidence.provider_host != expected_host:
            raise ProofError("provider host mismatch")
        issued = int(time.time()) if now is None else now
        payload = _ProofPayload(
            issuer_id=self.issuer_id,
            enrollment_id=enrollment_id,
            public_course_id=tutorial.course_public_id,
            tutorial_id=tutorial.tutorial_id,
            session_binding=evidence.session_binding,
            issued_at=issued,
            expires_at=issued + self.ttl_seconds,
            nonce=secrets.token_hex(16),
        )
        return EnrollmentProof(payload, self.__mac(payload))


class EnrollmentProofVerifier:
    def __init__(self, issuer: EnrollmentProofIssuer, expected_session_binding: str):
        self._issuer = issuer
        self._expected_session_binding = expected_session_binding

    def verify(self, proof: EnrollmentProof, tutorial: TutorialRecord, now: int | None = None) -> None:
        if not isinstance(proof, EnrollmentProof):
            raise ProofError("invalid proof type")
        p = proof._payload
        if p.issuer_id != self._issuer.issuer_id:
            raise ProofError("unknown proof issuer")
        if not self._issuer.verify_mac(p, proof._mac):
            raise ProofError("invalid proof MAC")
        current = int(time.time()) if now is None else now
        if current > p.expires_at:
            raise ProofError("proof expired")
        if p.session_binding != self._expected_session_binding:
            raise ProofError("account/session mismatch")
        if p.public_course_id != tutorial.course_public_id or p.tutorial_id != tutorial.tutorial_id:
            raise ProofError("proof does not bind this tutorial")
