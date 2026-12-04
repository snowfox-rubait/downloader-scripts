import unittest

from edgecourse_offline.compat import CompatibilityError, PINNED_YTDLP_VERSION
from edgecourse_offline.enrollment import ProofError
from edgecourse_offline.resolver import TutorialRecord
from edgecourse_offline.routing import ProviderRouter


def tut(is_demo=False, provider="vidinfra", indicator="video"):
    return TutorialRecord(152, 40659, 0, (152,), indicator, is_demo, provider, "https://player.vidinfra.com/x/default/x", ("video_link",))


class Phase3RoutingTests(unittest.TestCase):
    def test_non_demo_requires_proof_demo_and_delegation(self):
        router = ProviderRouter(ytdlp_version=PINNED_YTDLP_VERSION)
        with self.assertRaises(ProofError):
            router.route(tut())
        self.assertEqual(router.route(tut(is_demo=True)).action, "vidinfra_hls")
        self.assertEqual(router.route(tut(is_demo=True, provider="youtube")).action, "delegate_ytdlp")
        self.assertEqual(router.route(tut(indicator="pdf")).action, "non_video")
        with self.assertRaises(CompatibilityError):
            ProviderRouter(ytdlp_version="0.0.0").route(tut(is_demo=True))


if __name__ == "__main__":
    unittest.main()
