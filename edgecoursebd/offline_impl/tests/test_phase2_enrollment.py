import inspect
import unittest

from edgecourse_offline.enrollment import EnrollmentProof, EnrollmentProofIssuer, EnrollmentProofVerifier, ProofError, _ProofPayload
from edgecourse_offline.resolver import TutorialRecord
from edgecourse_offline.session import SessionEvidence


def tut():
    return TutorialRecord(152, 40659, 0, (152,), "video", False, "vidinfra", "https://player.vidinfra.com/x/default/x", ("video_link",))


class FakeTrustedProvider:
    def __init__(self, binding="session-a", enrollments=frozenset({152}), loaded=True):
        self.binding = binding
        self.enrollments = enrollments
        self.loaded = loaded

    def evidence_for(self, enrollment_id, tutorial_id):
        return SessionEvidence(self.binding, self.enrollments, self.loaded, "player.vidinfra.com")


class Phase2EnrollmentTests(unittest.TestCase):
    def test_issuer_obtains_evidence_from_trusted_provider_only(self):
        issuer = EnrollmentProofIssuer(FakeTrustedProvider())
        proof = issuer.issue(152, tut(), now=100)
        EnrollmentProofVerifier(issuer, "session-a").verify(proof, tut(), now=101)
        params = inspect.signature(issuer.issue).parameters
        self.assertNotIn("evidence", params)
        with self.assertRaises(TypeError):
            issuer.issue(152, tut(), evidence=SessionEvidence("session-a", frozenset({152}), True, "player.vidinfra.com"))  # type: ignore[call-arg]

    def test_forged_expired_mismatch_and_mac_key_access(self):
        issuer = EnrollmentProofIssuer(FakeTrustedProvider())
        proof = issuer.issue(152, tut(), now=100)
        forged = EnrollmentProof(_ProofPayload(issuer.issuer_id, 152, 152, 40659, "session-a", 100, 700, "x"), "bad")
        with self.assertRaises(ProofError):
            EnrollmentProofVerifier(issuer, "session-a").verify(forged, tut(), now=101)
        with self.assertRaises(ProofError):
            EnrollmentProofVerifier(issuer, "session-a").verify(proof, tut(), now=10000)
        with self.assertRaises(ProofError):
            EnrollmentProofVerifier(issuer, "session-b").verify(proof, tut(), now=101)
        self.assertFalse(hasattr(issuer, "key"))
        self.assertFalse(hasattr(issuer, "_key"))


if __name__ == "__main__":
    unittest.main()
