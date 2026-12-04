import json
import logging
import pickle
import traceback
import unittest

from edgecourse_offline.jobstate import JobState, cancellation_error, retry_error, safe_temp_name
from edgecourse_offline.logging_utils import get_redacting_logger
from edgecourse_offline.security import SecretBytes, SecretText, assert_no_secrets, redact_text
from edgecourse_offline.vidinfra import parse_player_config


class Phase6SecurityTests(unittest.TestCase):
    def test_secret_serialization_nested_repr_and_job_state(self):
        cfg = parse_player_config('{"video":{"hls_url":"https://cdn.example/x.m3u8?sig=secret"},"cfg":{"key":"supersecretvalue"}}')
        nested = repr({"cfg": [cfg], "secret": SecretText("supersecretvalue")})
        assert_no_secrets(nested, ["supersecretvalue"])
        with self.assertRaises(Exception):
            pickle.dumps(SecretText("supersecretvalue"))
        with self.assertRaises(Exception):
            json.dumps({"x": SecretBytes(b"0123456789abcdef")})
        state = JobState("job-a", 152, 40659, "failed", "Authorization: Bearer abc content_id=xyz")
        assert_no_secrets(state.to_json(), ["abc", "xyz"])
        assert_no_secrets(safe_temp_name("job-a", 40659), ["supersecretvalue", "abc", "xyz"])

    def test_logger_exception_traceback_is_redacted(self):
        logger = get_redacting_logger("phase6-exception-test")
        with self.assertLogs("phase6-exception-test", level="DEBUG") as logs:
            try:
                raise ValueError("token=supersecretvalue123")
            except ValueError:
                logger.exception("fetch failed")
        output = "\n".join(logs.output)
        assert_no_secrets(output, ["supersecretvalue123"])
        self.assertIn("ValueError", output)

    def test_debug_logging_traceback_cancellation_retry_redaction(self):
        logger = get_redacting_logger("phase6-test")
        with self.assertLogs("phase6-test", level="DEBUG") as logs:
            logger.debug("Authorization: Bearer abc content_id=xyz")
        assert_no_secrets("\n".join(logs.output), ["abc", "xyz"])
        sig = "sig" + "value123"
        xyz = "xyz" + "value123"
        try:
            raise retry_error(f"X-Auth-Signature: {sig} content_id={xyz}")
        except Exception:
            tb = traceback.format_exc()
        assert_no_secrets(tb, [sig, xyz])
        assert_no_secrets(str(cancellation_error()), ["supersecretvalue"])
        assert_no_secrets(redact_text("token=abc"), ["abc"])


if __name__ == "__main__":
    unittest.main()
