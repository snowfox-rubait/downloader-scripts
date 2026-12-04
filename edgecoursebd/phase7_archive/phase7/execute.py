"""Phase 7 single-request execution harness.

Scope: lesson 40659 only; metadata playlist retrieval only to extract the
EXT-X-KEY URI; exactly one signed KMS GET; no segments/media downloads.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, "/root/offline_impl")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from edgecourse_offline.enrollment import EnrollmentProofIssuer, EnrollmentProofVerifier
from edgecourse_offline.resolver import resolve_course_html
from edgecourse_offline.routing import ProviderRouter
from edgecourse_offline.session import SessionEvidence
from edgecourse_offline.vidinfra import parse_master_playlist, parse_player_config
from signer import Phase7KmsSigner, validate_kms_url
from transport import OneShotKmsTransport, fetch_text

EXPECTED_KMS_FORMAT = "HTTP 200 with raw 16-byte AES-128 key body"


class BrowserEvidenceProvider:
    def __init__(self, evidence: SessionEvidence):
        self._evidence = evidence

    def evidence_for(self, enrollment_id: int, tutorial_id: int) -> SessionEvidence:
        return self._evidence


def extract_hls_url(player_html: str) -> str:
    m = re.search(r'"hls_url"\s*:\s*"([^"]+)"', player_html)
    if not m:
        raise RuntimeError("hls_url missing")
    url = m.group(1).replace("\\/", "/")
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not (parts.hostname or "").endswith(".tenbytecdn.com") or not parts.path.endswith("/playlist.m3u8"):
        raise RuntimeError("hls_url validation failed")
    return url


def extract_key_uri(media_playlist: str) -> str:
    m = re.search(r'#EXT-X-KEY:[^\n]*URI="([^"]+)"', media_playlist)
    if not m:
        raise RuntimeError("EXT-X-KEY URI missing")
    return m.group(1)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--course-html", required=True)
    parser.add_argument("--evidence-json", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    result = {
        "phase": 7,
        "lesson_id": 40659,
        "expected_kms_format": EXPECTED_KMS_FORMAT,
        "proof_verified": False,
        "player_config_ok": False,
        "kms_uri_validated": False,
        "request_count": 0,
        "http_status": None,
        "response_validation_ok": False,
        "key_length_ok": False,
        "failure": None,
    }
    try:
        course = resolve_course_html(Path(args.course_html).read_text(encoding="utf-8", errors="ignore"), 152)
        tutorial = next(t for t in course.tutorials if t.tutorial_id == 40659)
        if tutorial.is_demo or tutorial.indicator != "video" or tutorial.provider_kind != "vidinfra" or not tutorial.provider_locator:
            raise RuntimeError("tutorial contract failed")

        raw_evidence = json.loads(Path(args.evidence_json).read_text())
        evidence = SessionEvidence(
            session_binding=str(raw_evidence["session_binding"]),
            enrollment_ids=frozenset(int(x) for x in raw_evidence["enrollment_ids"]),
            lesson_loaded=bool(raw_evidence["lesson_loaded"]),
            provider_host=raw_evidence.get("provider_host"),
        )
        issuer = EnrollmentProofIssuer(BrowserEvidenceProvider(evidence))
        proof = issuer.issue(152, tutorial)
        verifier = EnrollmentProofVerifier(issuer, evidence.session_binding)
        verifier.verify(proof, tutorial)
        ProviderRouter(verifier=verifier).route(tutorial, proof=proof)
        result["proof_verified"] = True

        player_html = fetch_text(tutorial.provider_locator)
        player_config = parse_player_config(player_html)
        result["player_config_ok"] = True
        hls_url = extract_hls_url(player_html)
        master = fetch_text(hls_url)
        variants = parse_master_playlist(master)
        if not variants:
            raise RuntimeError("master playlist variants missing")
        variant = next((v for v in variants if v.resolution == "854x480"), variants[0])
        media_url = urllib.parse.urljoin(hls_url, variant.uri)
        media_parts = urllib.parse.urlsplit(media_url)
        if media_parts.scheme != "https" or not (media_parts.hostname or "").endswith(".tenbytecdn.com"):
            raise RuntimeError("media playlist host validation failed")
        media = fetch_text(media_url)
        key_uri = extract_key_uri(media)
        validate_kms_url(key_uri)
        result["kms_uri_validated"] = True

        signer = Phase7KmsSigner(player_config.key)
        headers = signer.sign("GET", key_uri)
        transport = OneShotKmsTransport()
        kms = transport.get_key(key_uri, headers)
        result.update({
            "request_count": kms.request_count,
            "http_status": kms.http_status,
            "response_validation_ok": kms.response_validation_ok,
            "key_length_ok": kms.key_length_ok,
            "failure": kms.failure,
        })
        player_config.key.clear()
    except Exception as exc:
        result["failure"] = type(exc).__name__
    Path(args.output).write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))
    return 0 if result["response_validation_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
