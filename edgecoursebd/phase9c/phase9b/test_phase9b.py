import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "offline_impl"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase9"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from catalog import EnrollmentRecord, StaticEnrollmentCatalogProvider, build_catalog, build_manifest
from edgecourse_offline.enrollment import EnrollmentProofIssuer, EnrollmentProofVerifier
from edgecourse_offline.session import SessionEvidence
from orchestrator import Orchestrator, Rejected, RunResult, YtDlpAdapter, derive_telemetry, validate_provider_url, validate_redirect, validate_telemetry
from phase9.test_phase9 import html_for, sample_course


class Provider:
    def __init__(self, ok=True): self.ok = ok
    def evidence_for(self, enrollment_id, tutorial_id):
        return SessionEvidence("session-1", frozenset({1}) if self.ok else frozenset(), self.ok, None)


class FakeRunner:
    def __init__(self, mode="success"):
        self.mode = mode; self.calls = []
    def __call__(self, argv, env, timeout):
        self.calls.append((argv, env))
        if "--version" in argv:
            return RunResult(0, "2026.11.23\n")
        out = Path(argv[argv.index("-o") + 1])
        if self.mode == "success":
            out.parent.mkdir(parents=True, exist_ok=True)
            Path(str(out).replace("%(ext)s", "mp4")).write_bytes(b"video")
            return RunResult(0)
        if self.mode == "transient_once" and len([c for c in self.calls if "--version" not in c[0]]) == 1:
            return RunResult(75, stderr="transient")
        if self.mode == "transient_once":
            Path(str(out).replace("%(ext)s", "mp4")).write_bytes(b"video")
            return RunResult(0)
        if self.mode == "timeout":
            Path(str(out).replace("%(ext)s", "mp4.part")).write_bytes(b"partial")
            return RunResult(124, timed_out=True)
        return RunResult(1, stderr="permanent")


def setup(mode="success", proof_ok=True):
    class H:
        def get_course_html(self, p): return html_for(sample_course())
    catalog = build_catalog(StaticEnrollmentCatalogProvider((EnrollmentRecord(1, "Course A", 2, "verified", "test"),)), H())
    manifest = build_manifest(catalog)
    issuer = EnrollmentProofIssuer(Provider(proof_ok))
    verifier = EnrollmentProofVerifier(issuer, "session-1")
    runner = FakeRunner(mode)
    adapter = YtDlpAdapter(runner=runner, version_runner=runner)
    tmp = tempfile.TemporaryDirectory()
    orch = Orchestrator(catalog, Path(tmp.name), issuer, verifier, adapter)
    return tmp, orch, manifest[0], runner


class Phase9BTests(unittest.TestCase):
    def test_success_skip_and_state(self):
        tmp, orch, entry, runner = setup()
        self.assertEqual(orch.run_entry(entry)["status"], "completed")
        self.assertEqual(orch.run_entry(entry)["status"], "skipped_completed")
        self.assertTrue((Path(tmp.name) / "download-state.json").exists())

    def test_auth_failure_prevents_subprocess(self):
        tmp, orch, entry, runner = setup(proof_ok=False)
        self.assertEqual(orch.run_entry(entry)["status"], "rejected_proof")
        self.assertEqual(runner.calls, [])

    def test_transient_retry_and_timeout_resumable(self):
        tmp, orch, entry, runner = setup("transient_once")
        self.assertEqual(orch.run_entry(entry)["status"], "completed")
        tmp2, orch2, entry2, runner2 = setup("timeout")
        self.assertEqual(orch2.run_entry(entry2)["status"], "cancelled_resumable")

    def test_provider_redirect_and_malicious_url_validation(self):
        validate_provider_url("youtube", "https://www.youtube.com/watch?v=x")
        with self.assertRaises(Rejected): validate_provider_url("youtube", "http://www.youtube.com/watch?v=x")
        with self.assertRaises(Rejected): validate_redirect("vimeo", "https://evil.example/video")
        with self.assertRaises(Rejected): validate_provider_url("youtube", "file:///etc/passwd")

    def test_playlist_version_proof_expiry_redaction_atomicity_and_hostile_argv(self):
        tmp, orch, entry, runner = setup()
        playlist = dict(entry, url="https://www.youtube.com/watch?v=x&list=abc")
        self.assertEqual(orch.run_entry(playlist)["status"], "rejected_proof")
        self.assertEqual(runner.calls, [])
        bad_version = YtDlpAdapter(runner=lambda argv, env, timeout: RunResult(0, "2025.01.01\n"), version_runner=lambda argv, env, timeout: RunResult(0, "2025.01.01\n"))
        with self.assertRaises(Rejected): bad_version.verify_version()
        from edgecourse_offline.enrollment import ProofError
        from edgecourse_offline.resolver import TutorialRecord
        issuer = EnrollmentProofIssuer(Provider(True), ttl_seconds=1)
        verifier = EnrollmentProofVerifier(issuer, "session-1")
        record = TutorialRecord(2, 10, 0, (2,), "video", False, "youtube", entry["url"], ())
        proof = issuer.issue(1, record, now=100)
        with self.assertRaises(ProofError): verifier.verify(proof, record, now=1000)
        orch.run_entry(entry)
        history = (Path(tmp.name) / "download-history.jsonl").read_text().lower()
        for forbidden in ("session-1", "cookie", "token", "signature", "nonce"):
            self.assertNotIn(forbidden, history)
        self.assertFalse((Path(tmp.name) / "download-state.tmp").exists())
        argv = runner.calls[-1][0]
        self.assertIn("--no-playlist", argv)
        self.assertIn("--ignore-config", argv)
        self.assertIsInstance(argv, list)

    def test_telemetry_hostile_output_schema_and_retry_independence(self):
        telemetry = derive_telemetry(RunResult(1, "", "HTTP Error 403 cookie=secret token=secret https://example.test/?x=secret"), False, True)
        encoded = json.dumps(telemetry)
        for forbidden in ("secret", "cookie", "token", "example.test"):
            self.assertNotIn(forbidden, encoded)
        self.assertEqual(telemetry["inferred"]["http_status_class"], {"value": "4xx", "provenance": ["parsed_http_status"]})
        generic = derive_telemetry(RunResult(1, "", "HTTP Error 418"), False, False)
        self.assertEqual(generic["inferred"]["http_status_class"]["value"], "4xx")
        self.assertEqual(generic["inferred"]["error_category"], {"value": "unknown", "provenance": ["none"]})
        self.assertTrue(telemetry["observed"]["partial_file_present"])
        self.assertEqual(telemetry["inferred"]["transfer_started"], {"value": "unknown", "provenance": ["none"]})
        bad = json.loads(encoded); bad["yt_dlp_exit_code"] = True
        with self.assertRaises(ValueError): validate_telemetry(bad)
        bad = json.loads(encoded); bad["inferred"]["error_category"]["provenance"] = ["none", "parsed_http_status"]
        with self.assertRaises(ValueError): validate_telemetry(bad)
        bad = json.loads(encoded); bad["inferred"]["transfer_started"] = {"value": False, "provenance": ["none"]}
        with self.assertRaises(ValueError): validate_telemetry(bad)
        tmp, orch, entry, runner = setup("permanent")
        result = orch.run_entry(entry)
        self.assertEqual(result["status"], "failed_permanent")
        self.assertEqual(result["telemetry"]["inferred"]["error_category"]["value"], "unknown")
        self.assertEqual(len([call for call in runner.calls if "--version" not in call[0]]), 1)

    def test_output_containment_and_env_isolation(self):
        tmp, orch, entry, runner = setup()
        bad = dict(entry, output="../escape.%(ext)s")
        self.assertEqual(orch.run_entry(bad)["status"], "rejected_ineligible")
        orch.run_entry(entry)
        env = runner.calls[-1][1]
        self.assertNotIn("COOKIE", json.dumps(env).upper())


if __name__ == "__main__":
    unittest.main()
