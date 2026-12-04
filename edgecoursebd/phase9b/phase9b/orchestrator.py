"""Phase 9B supported-provider download orchestration (fake-tested; no live downloads in tests)."""
from __future__ import annotations

import json
import os
import shutil
import signal
import subprocess
import time
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

from edgecourse_offline.enrollment import EnrollmentProofIssuer, EnrollmentProofVerifier, ProofError
from edgecourse_offline.resolver import TutorialRecord

PINNED_YTDLP = "2026.11.23"
ALLOWLIST = {
    "youtube": {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtube-nocookie.com"},
    "vimeo": {"vimeo.com", "www.vimeo.com", "player.vimeo.com"},
}
TRANSIENT_MARKERS = ("transient", "temporarily", "timed out", "connection reset", "503", "429")


class Rejected(RuntimeError):
    pass


@dataclass(frozen=True)
class RunResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


def validate_provider_url(provider: str, url: str) -> None:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWLIST.get(provider, set()):
        raise Rejected("provider URL validation failed")
    if parts.username or parts.password:
        raise Rejected("provider URL credentials rejected")


def validate_redirect(provider: str, url: str) -> None:
    validate_provider_url(provider, url)


def validate_single_item_url(provider: str, url: str) -> None:
    validate_provider_url(provider, url)
    parts = urllib.parse.urlsplit(url)
    query = urllib.parse.parse_qs(parts.query)
    if "list" in query or "playlist" in parts.path.lower():
        raise Rejected("playlist URL rejected")


class SubprocessRunner:
    def __call__(self, argv: list[str], env: dict[str, str], timeout: float) -> RunResult:
        proc = subprocess.Popen(argv, shell=False, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            out, err = proc.communicate(timeout=timeout)
            return RunResult(proc.returncode, out[:4000], err[:4000])
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                out, err = proc.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                out, err = proc.communicate()
            return RunResult(124, out[:4000], err[:4000], timed_out=True)


class YtDlpAdapter:
    def __init__(self, runner=None, version_runner=None):
        self.runner = runner or SubprocessRunner()
        self.version_runner = version_runner or self.runner
        self._version_ok = False

    def verify_version(self) -> None:
        result = self.version_runner(["yt-dlp", "--ignore-config", "--version"], controlled_env(), 10)
        if result.returncode != 0 or result.stdout.strip() != PINNED_YTDLP:
            raise Rejected("yt-dlp version mismatch")
        self._version_ok = True

    def download(self, provider: str, url: str, output_template: Path, timeout: float = 3600) -> RunResult:
        validate_single_item_url(provider, url)
        if not self._version_ok:
            self.verify_version()
        extractor = "youtube" if provider == "youtube" else "vimeo"
        argv = ["yt-dlp", "--ignore-config", "--no-playlist", "--use-extractors", extractor, "--continue", "--no-overwrites", "-o", str(output_template), url]
        return self.runner(argv, controlled_env(), timeout)


def controlled_env() -> dict[str, str]:
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": "/nonexistent", "LANG": "C.UTF-8"}


class StateStore:
    def __init__(self, root: Path):
        self.root = root
        self.state_path = root / "download-state.json"
        self.history_path = root / "download-history.jsonl"
        self.state = json.loads(self.state_path.read_text()) if self.state_path.exists() else {}

    def save(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, indent=2, sort_keys=True) + "\n")
        os.replace(tmp, self.state_path)

    def event(self, entry: dict) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        with self.history_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")


class Orchestrator:
    def __init__(self, catalog: dict, root: Path, issuer: EnrollmentProofIssuer, verifier: EnrollmentProofVerifier, adapter: YtDlpAdapter, max_attempts: int = 2, backoff_seconds: float = 0):
        self.catalog = catalog
        self.root = root.resolve()
        self.issuer = issuer
        self.verifier = verifier
        self.adapter = adapter
        self.max_attempts = max_attempts
        self.backoff_seconds = backoff_seconds
        self.store = StateStore(root)

    def _catalog_tutorial(self, entry: dict) -> tuple[dict, dict]:
        for course in self.catalog["courses"]:
            if course["enrollment_id"] == entry["enrollment_id"] and course["public_course_id"] == entry["public_course_id"]:
                ids = [t["tutorial_id"] for t in course["tutorials"]]
                if len(ids) != len(set(ids)):
                    raise Rejected("duplicate tutorial id")
                for tutorial in course["tutorials"]:
                    if tutorial["tutorial_id"] == entry["tutorial_id"]:
                        return course, tutorial
        raise Rejected("catalog tutorial not found")

    def _authorize(self, entry: dict) -> tuple[dict, dict]:
        course, tutorial = self._catalog_tutorial(entry)
        if course["mapping_status"] != "verified":
            raise Rejected("mapping not verified")
        if tutorial["eligibility"] != "eligible_supported" or tutorial["provider_kind"] not in ALLOWLIST:
            raise Rejected("provider not eligible")
        validate_single_item_url(tutorial["provider_kind"], entry["url"])
        if not tutorial["is_demo"]:
            record = TutorialRecord(course["public_course_id"], tutorial["tutorial_id"], tutorial["order_index"], tuple(p["id"] for p in tutorial["path"]), tutorial["indicator"], tutorial["is_demo"], tutorial["provider_kind"], entry["url"], tuple(tutorial["link_fields"]))
            proof = self.issuer.issue(course["enrollment_id"], record)
            self.verifier.verify(proof, record)
        return course, tutorial

    def _output_path(self, entry: dict) -> Path:
        out = (self.root / entry["output"]).resolve()
        if self.root not in out.parents and out != self.root:
            raise Rejected("output path escapes root")
        return out

    def _final_file(self, template: Path) -> Path | None:
        prefix = template.name.replace(".%(ext)s", "")
        for candidate in sorted(template.parent.glob(prefix + ".*")):
            if candidate.suffix == ".part" or candidate.name.endswith(".part"):
                continue
            if candidate.is_file() and candidate.stat().st_size > 0:
                return candidate
        return None

    def run_entry(self, entry: dict) -> dict:
        key = entry["idempotency_key"]
        try:
            out_template = self._output_path(entry)
        except Rejected:
            result = {"idempotency_key": key, "status": "rejected_ineligible", "error_class": "output_path"}
            self.store.state[key] = result; self.store.save(); self.store.event(result); return result
        existing = self._final_file(out_template)
        if self.store.state.get(key, {}).get("status") == "completed" and existing:
            result = {"idempotency_key": key, "status": "skipped_completed", "output": str(existing.relative_to(self.root)), "bytes": existing.stat().st_size}
            self.store.event(result); return result
        for attempt in range(1, self.max_attempts + 1):
            try:
                _, tutorial = self._authorize(entry)
            except (Rejected, ProofError):
                result = {"idempotency_key": key, "status": "rejected_proof", "attempt": attempt, "error_class": "authorization"}
                self.store.state[key] = result; self.store.save(); self.store.event(result); return result
            out_template.parent.mkdir(parents=True, exist_ok=True)
            run = self.adapter.download(tutorial["provider_kind"], entry["url"], out_template)
            final = self._final_file(out_template)
            if run.returncode == 0 and final:
                ffprobe_status = "unavailable"
                if shutil.which("ffprobe"):
                    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(final)], shell=False, capture_output=True, text=True, timeout=30)
                    ffprobe_status = "ok" if probe.returncode == 0 else "failed"
                result = {"idempotency_key": key, "status": "completed", "attempt": attempt, "output": str(final.relative_to(self.root)), "bytes": final.stat().st_size, "ffprobe_status": ffprobe_status}
                self.store.state[key] = result; self.store.save(); self.store.event(result); return result
            transient = run.timed_out or run.returncode == 75 or any(m in run.stderr.lower() for m in TRANSIENT_MARKERS)
            status = "cancelled_resumable" if run.timed_out else ("failed_transient" if transient else "failed_permanent")
            result = {"idempotency_key": key, "status": status, "attempt": attempt, "error_class": "transient" if transient else "permanent"}
            self.store.state[key] = result; self.store.save(); self.store.event(result)
            if not transient or attempt == self.max_attempts:
                return result
            if self.backoff_seconds:
                time.sleep(self.backoff_seconds)
        return result
