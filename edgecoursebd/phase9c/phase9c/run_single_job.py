from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "offline_impl"))
sys.path.insert(0, str(ROOT))

from edgecourse_offline.enrollment import EnrollmentProofIssuer, EnrollmentProofVerifier  # noqa: E402
from edgecourse_offline.session import SessionEvidence  # noqa: E402
from phase9b.orchestrator import Orchestrator, YtDlpAdapter  # noqa: E402


class EvidenceProvider:
    def __init__(self, evidence: dict, session_binding: str):
        self.evidence = evidence
        self.session_binding = session_binding

    def evidence_for(self, enrollment_id: int, tutorial_id: int) -> SessionEvidence:
        matched = self.evidence.get("enrollment_id") == enrollment_id and self.evidence.get("tutorial_id") == tutorial_id
        return SessionEvidence(
            session_binding=self.session_binding,
            enrollment_ids=frozenset({enrollment_id}) if matched else frozenset(),
            lesson_loaded=bool(matched),
            provider_host=None,
        )


class PartialGuardAdapter:
    def __init__(self, inner, output_root: Path):
        self.inner = inner
        self.output_root = output_root

    def download(self, provider: str, url: str, output_template: Path, timeout: float = 3600):
        if list(self.output_root.rglob("*.part")):
            raise RuntimeError("partial output present; Phase 9C stops without resume")
        return self.inner.download(provider, url, output_template, timeout)


def validate_evidence(evidence: dict, entry: dict) -> None:
    if evidence.get("source") != "browser_authenticated_mycourses":
        raise SystemExit("enrollment evidence source rejected")
    if evidence.get("enrollment_id") != entry["enrollment_id"] or evidence.get("tutorial_id") != entry["tutorial_id"]:
        raise SystemExit("enrollment evidence does not match selected job")
    if evidence.get("provider_kind") != entry["provider_kind"]:
        raise SystemExit("enrollment evidence provider mismatch")
    observed_at = evidence.get("observed_at")
    if not isinstance(observed_at, (int, float)) or time.time() - observed_at > 300:
        raise SystemExit("enrollment evidence stale or missing observed_at")
    forbidden = {"cookie", "token", "proof", "session_binding", "authorization", "password"}
    if forbidden.intersection(evidence.keys()):
        raise SystemExit("enrollment evidence contains forbidden secret fields")


def select_entry(manifest: list[dict], job_id: str) -> dict:
    matches = [entry for entry in manifest if entry.get("idempotency_key") == job_id]
    if len(matches) != 1:
        raise SystemExit(f"expected exactly one manifest entry for job id, found {len(matches)}")
    return matches[0]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", required=True)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--output-root", required=True)
    parser.add_argument("--catalog-sha256", required=True)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--max-attempts", type=int, default=2)
    parser.add_argument("--dry-select", action="store_true")
    args = parser.parse_args()

    if sha256_file(Path(args.catalog)) != args.catalog_sha256:
        raise SystemExit("catalog SHA-256 mismatch")
    if sha256_file(Path(args.manifest)) != args.manifest_sha256:
        raise SystemExit("manifest SHA-256 mismatch")
    catalog = json.loads(Path(args.catalog).read_text())
    manifest = json.loads(Path(args.manifest).read_text())
    entry = select_entry(manifest, args.job_id)
    if args.dry_select:
        print(json.dumps({k: entry[k] for k in ("enrollment_id", "tutorial_id", "provider_kind", "idempotency_key")}, sort_keys=True))
        return 0

    evidence = json.loads(Path(args.evidence).read_text())
    validate_evidence(evidence, entry)
    session_binding = uuid.uuid4().hex
    provider = EvidenceProvider(evidence, session_binding)
    issuer = EnrollmentProofIssuer(provider, ttl_seconds=300)
    verifier = EnrollmentProofVerifier(issuer, session_binding)
    orchestrator = Orchestrator(catalog, Path(args.output_root), issuer, verifier, PartialGuardAdapter(YtDlpAdapter(), Path(args.output_root)), max_attempts=args.max_attempts)
    result = orchestrator.run_entry(entry)
    print(json.dumps(result, sort_keys=True))
    if result.get("status") == "completed":
        output = Path(args.output_root) / result["output"]
        history_path = Path(args.output_root) / "download-history.jsonl"
        completed_before = history_path.read_text().count('"status": "completed"') if history_path.exists() else 0
        before = {"bytes": output.stat().st_size, "sha256": sha256_file(output), "completed_history_entries": completed_before}
        skip = orchestrator.run_entry(entry)
        completed_after = history_path.read_text().count('"status": "completed"') if history_path.exists() else 0
        after = {"bytes": output.stat().st_size, "sha256": sha256_file(output), "completed_history_entries": completed_after}
        print(json.dumps({"skip_verification": skip, "before": before, "after": after, "unchanged": before == after}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
