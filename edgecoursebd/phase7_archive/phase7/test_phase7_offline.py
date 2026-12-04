import hashlib
import hmac
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "offline_impl"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from edgecourse_offline.security import SecretText
from signer import Phase7KmsSigner, SignerError, validate_kms_url
from transport import OneRequestLimitExceeded, OneShotKmsTransport


class FakeResponse:
    status = 200
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def read(self): return b"0123456789abcdef"


class FakeOpener:
    def __init__(self): self.calls = 0
    def open(self, request, timeout=0):
        self.calls += 1
        return FakeResponse()


class Phase7OfflineTests(unittest.TestCase):
    def test_signer_headers_and_url_validation(self):
        signer = Phase7KmsSigner(SecretText("secret"), clock=lambda: 123, nonce_factory=lambda: "a" * 24)
        headers = signer.sign("GET", "https://kms.vidinfra.com/v1/keys?content_id=abc")
        self.assertEqual(headers["X-Auth-Timestamp"], "123")
        self.assertEqual(headers["X-Auth-Nonce"], "a" * 24)
        self.assertEqual(len(headers["X-Auth-Signature"]), 64)
        with self.assertRaises(SignerError):
            signer.sign("POST", "https://kms.vidinfra.com/v1/keys?content_id=abc")
        with self.assertRaises(SignerError):
            validate_kms_url("https://example.com/v1/keys?content_id=abc")
        with self.assertRaises(SignerError):
            validate_kms_url("https://kms.vidinfra.com/v1/keys?content_id=abc&extra=1")

    def test_canonical_message_matches_player_construction(self):
        signer = Phase7KmsSigner(SecretText("  abc  "), clock=lambda: 123, nonce_factory=lambda: "n" * 24)
        headers = signer.sign("GET", "https://kms.vidinfra.com/v1/keys?content_id=abc")
        expected = hmac.new(b"cba", b"GET|/v1/keys|content_id=abc|123|" + b"n" * 24, hashlib.sha256).hexdigest()
        self.assertEqual(headers["X-Auth-Signature"], expected)

    def test_one_shot_transport_limit(self):
        opener = FakeOpener()
        transport = OneShotKmsTransport(opener=opener)
        result = transport.get_key("https://kms.vidinfra.com/v1/keys?content_id=abc", {})
        self.assertTrue(result.response_validation_ok)
        self.assertEqual(opener.calls, 1)
        with self.assertRaises(OneRequestLimitExceeded):
            transport.get_key("https://kms.vidinfra.com/v1/keys?content_id=abc", {})
        self.assertEqual(opener.calls, 1)


if __name__ == "__main__":
    unittest.main()
