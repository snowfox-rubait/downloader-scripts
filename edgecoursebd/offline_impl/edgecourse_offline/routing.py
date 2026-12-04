"""Provider routing with enrollment gate."""
from __future__ import annotations

from dataclasses import dataclass

from .compat import check_ytdlp_compatibility
from .enrollment import EnrollmentProof, EnrollmentProofVerifier, ProofError
from .resolver import TutorialRecord


@dataclass(frozen=True)
class RouteDecision:
    provider_kind: str
    action: str
    requires_proof: bool


class ProviderRouter:
    def __init__(self, verifier: EnrollmentProofVerifier | None = None, ytdlp_version: str | None = None):
        self._verifier = verifier
        self._ytdlp_version = ytdlp_version

    def route(self, tutorial: TutorialRecord, proof: EnrollmentProof | None = None) -> RouteDecision:
        if tutorial.indicator != "video":
            return RouteDecision(tutorial.provider_kind, "non_video", False)
        if not tutorial.is_demo:
            if proof is None or self._verifier is None:
                raise ProofError("enrollment proof required")
            self._verifier.verify(proof, tutorial)
        if tutorial.provider_kind == "vidinfra":
            check_ytdlp_compatibility(version=self._ytdlp_version)
            return RouteDecision("vidinfra", "vidinfra_hls", not tutorial.is_demo)
        if tutorial.provider_kind in {"youtube", "vimeo"}:
            return RouteDecision(tutorial.provider_kind, "delegate_ytdlp", not tutorial.is_demo)
        return RouteDecision(tutorial.provider_kind, "unsupported", not tutorial.is_demo)
