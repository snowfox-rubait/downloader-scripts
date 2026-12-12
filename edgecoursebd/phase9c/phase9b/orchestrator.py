"""Phase 9B supported-provider download orchestration (fake-tested; no live downloads in tests)."""
from __future__ import annotations

import json
import os
import re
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


TELEMETRY_STAGES = {"authorization", "url_validation", "version_check", "extraction", "download", "output_verification", "state_handling", "unknown"}
TELEMETRY_CATEGORIES = {"auth_required", "forbidden", "not_found", "rate_limited", "network_transient", "provider_unavailable", "unsupported_url", "extractor_error", "timeout", "output_missing", "unknown"}
TELEMETRY_HTTP = {"2xx", "3xx", "4xx", "5xx", "unknown"}
TELEMETRY_PROVENANCE = {"observed_exit_code", "observed_file_state", "parsed_http_status", "stderr_marker", "progress_event", "none"}


def _inferred(value, provenance):
    return {"value": value, "provenance": provenance}


def validate_telemetry(telemetry: dict) -> dict:
    if not isinstance(telemetry, dict) or set(telemetry) != {"yt_dlp_exit_code", "observed", "inferred"}:
        raise ValueError("invalid telemetry keys")
    code = telemetry["yt_dlp_exit_code"]
    if code is not None and (isinstance(code, bool) or not isinstance(code, int)):
        raise ValueError("invalid yt_dlp_exit_code")
    observed = telemetry["observed"]
    if not isinstance(observed, dict) or set(observed) != {"timed_out", "final_file_present", "partial_file_present"}:
        raise ValueError("invalid observed keys")
    if any(not isinstance(value, bool) for value in observed.values()):
        raise ValueError("invalid observed types")
    inferred = telemetry["inferred"]
    if not isinstance(inferred, dict) or set(inferred) != {"failure_stage", "error_category", "http_status_class", "transfer_started"}:
        raise ValueError("invalid inferred keys")
    allowed = {"failure_stage": TELEMETRY_STAGES, "error_category": TELEMETRY_CATEGORIES, "http_status_class": TELEMETRY_HTTP}
    for field, item in inferred.items():
        if not isinstance(item, dict) or set(item) != {"value", "provenance"}:
            raise ValueError("invalid inferred field")
        provenance = item["provenance"]
        if not isinstance(provenance, list) or not provenance or any(not isinstance(p, str) or p not in TELEMETRY_PROVENANCE for p in provenance):
            raise ValueError("invalid provenance")
        if "none" in provenance and provenance != ["none"]:
            raise ValueError("none provenance must be exclusive")
        value = item["value"]
        if field == "transfer_started":
            if value is True and provenance != ["progress_event"]:
                raise ValueError("transfer true requires progress_event")
            if value is False and provenance != ["stderr_marker"]:
                raise ValueError("transfer false requires authoritative marker")
            if value == "unknown" and provenance != ["none"]:
                raise ValueError("transfer unknown requires none")
            if value not in (True, False, "unknown"):
                raise ValueError("invalid transfer_started")
        else:
            if value not in allowed[field]:
                raise ValueError("invalid inferred value")
            if value == "unknown" and provenance != ["none"]:
                raise ValueError("unknown requires none provenance")
            if value != "unknown" and provenance == ["none"]:
                raise ValueError("known value requires evidence")
            if field == "http_status_class" and value != "unknown" and provenance != ["parsed_http_status"]:
                raise ValueError("http class requires parsed_http_status")
    return telemetry


def derive_telemetry(run: RunResult, final_present: bool, partial_present: bool) -> dict:
    stage = _inferred("unknown", ["none"])
    category = _inferred("unknown", ["none"])
    http_class = _inferred("unknown", ["none"])
    transfer = _inferred("unknown", ["none"])
    text = f"{run.stdout}\n{run.stderr}"
    match = re.search(r"HTTP(?: Error)?\s+(\d{3})", text)
    if match:
        status = int(match.group(1))
        http_class = _inferred(f"{status // 100}xx", ["parsed_http_status"])
        category = _inferred({401: "auth_required", 403: "forbidden", 404: "not_found", 429: "rate_limited"}.get(status, "provider_unavailable" if status >= 500 else "unknown"), ["parsed_http_status"] if status in {401, 403, 404, 429} or status >= 500 else ["none"])
        if category["value"] == "unknown":
            category = _inferred("unknown", ["none"])
    if run.timed_out:
        category = _inferred("timeout", ["observed_exit_code"])
    if "[download]" in run.stdout:
        transfer = _inferred(True, ["progress_event"])
        stage = _inferred("download", ["progress_event"])
    telemetry = {
        "yt_dlp_exit_code": run.returncode,
        "observed": {"timed_out": run.timed_out, "final_file_present": final_present, "partial_file_present": partial_present},
        "inferred": {"failure_stage": stage, "error_category": category, "http_status_class": http_class, "transfer_started": transfer},
    }
    return validate_telemetry(telemetry)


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
            partial_present = any(out_template.parent.rglob("*.part")) if out_template.parent.exists() else False
            telemetry = derive_telemetry(run, bool(final), partial_present)
            result = {"idempotency_key": key, "status": status, "attempt": attempt, "error_class": "transient" if transient else "permanent", "telemetry": telemetry}
            self.store.state[key] = result; self.store.save(); self.store.event(result)
            if not transient or attempt == self.max_attempts:
                return result
            if self.backoff_seconds:
                time.sleep(self.backoff_seconds)
        return result
