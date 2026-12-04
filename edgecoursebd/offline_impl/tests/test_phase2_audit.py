import unittest
from pathlib import Path

from edgecourse_offline.compat import PINNED_YTDLP_VERSION
from edgecourse_offline.enrollment import EnrollmentProofIssuer, EnrollmentProofVerifier, ProofError
from edgecourse_offline.resolver import TutorialRecord
from edgecourse_offline.routing import ProviderRouter
from edgecourse_offline.session import SessionEvidence

ROOT = Path(__file__).resolve().parents[1]


def tut():
    return TutorialRecord(152, 40659, 0, (152,), "video", False, "vidinfra", "https://player.vidinfra.com/x/default/x", ("video_link",))


class Provider:
    def evidence_for(self, enrollment_id, tutorial_id):
        return SessionEvidence("session-a", frozenset({152}), True, "player.vidinfra.com")


class Phase2AuditTests(unittest.TestCase):
    def test_no_protected_route_without_valid_session_bound_proof(self):
        issuer = EnrollmentProofIssuer(Provider())
        verifier = EnrollmentProofVerifier(issuer, "session-a")
        router = ProviderRouter(verifier=verifier, ytdlp_version=PINNED_YTDLP_VERSION)
        with self.assertRaises(ProofError):
            router.route(tut(), proof=None)
        proof = issuer.issue(152, tut())
        self.assertEqual(router.route(tut(), proof=proof).action, "vidinfra_hls")
        wrong_session = ProviderRouter(verifier=EnrollmentProofVerifier(issuer, "session-b"), ytdlp_version=PINNED_YTDLP_VERSION)
        with self.assertRaises(ProofError):
            wrong_session.route(tut(), proof=proof)

    def test_production_entry_points_are_gated(self):
        routing = (ROOT / "edgecourse_offline" / "routing.py").read_text()
        self.assertIn("self._verifier.verify(proof, tutorial)", routing)
        self.assertIn("check_ytdlp_compatibility", routing)
        ytdlp_hls = (ROOT / "edgecourse_offline" / "ytdlp_hls.py").read_text()
        self.assertIn("check_ytdlp_compatibility()", ytdlp_hls)
        self.assertNotIn("hls_aes", ytdlp_hls)


if __name__ == "__main__":
    unittest.main()
