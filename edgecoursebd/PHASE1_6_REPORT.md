# EdgeCourseBD Phases 1-6 Completion Report

Date: 2026-12-04
Status: Phases 1-6 closed on 2026-12-04 after final source-code review. Implementation commit: `bdad49871e34b676b4b816d1b00eb7b7cef930ef` in `snowfox-rubait/downloader-scripts`. Phase 7 is not started and is not authorized by this report.

## Test evidence

Previous count clarification: the earlier `9 tests / 8 passed / 1 skipped` was local `unittest` discovery before real-fixture and audit tests were added. Breakdown: Phase 1: 1, Phase 2: 2, Phase 3: 1, Phase 4: 1, Phase 5 mock: 1, Phase 5 yt-dlp compatibility: 1 skipped locally, Phase 6: 2. The skip reason was `yt-dlp not installed in this environment`; the same compatibility test was run separately in LXC 261.

Current local pytest command:

```bash
/tmp/edgecourse-pytest-venv/bin/python -m pytest tests -v -rs
```

Output:

```text
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0 -- /tmp/edgecourse-pytest-venv/bin/python
cachedir: .pytest_cache
rootdir: /home/hatch/workspace/edgecoursebd-research/offline_impl
collecting ... collected 13 items

tests/test_phase1_real_fixtures.py::Phase1RealFixtureTests::test_duplicate_handling_detects_duplicate_ids PASSED [  7%]
tests/test_phase1_real_fixtures.py::Phase1RealFixtureTests::test_real_fixtures_mixed_providers_types_order_no_duplicates PASSED [ 15%]
tests/test_phase1_resolver.py::Phase1ResolverTests::test_order_provider_and_path PASSED [ 23%]
tests/test_phase2_audit.py::Phase2AuditTests::test_no_protected_route_without_valid_session_bound_proof PASSED [ 30%]
tests/test_phase2_audit.py::Phase2AuditTests::test_production_entry_points_are_gated PASSED [ 38%]
tests/test_phase2_enrollment.py::Phase2EnrollmentTests::test_forged_expired_mismatch_and_mac_key_access PASSED [ 46%]
tests/test_phase2_enrollment.py::Phase2EnrollmentTests::test_issuer_obtains_evidence_from_trusted_provider_only PASSED [ 53%]
tests/test_phase3_routing.py::Phase3RoutingTests::test_non_demo_requires_proof_demo_and_delegation PASSED [ 61%]
tests/test_phase4_parsing.py::Phase4ParsingTests::test_player_and_playlists PASSED [ 69%]
tests/test_phase5_mock_hls.py::Phase5MockHlsTests::test_cross_job_isolation_stale_invalidation_single_flight PASSED [ 76%]
tests/test_phase5_ytdlp_compat.py::Phase5YtdlpCompatTests::test_pinned_hlsfd_receives_key_without_info_dict_secret SKIPPED [ 84%]
tests/test_phase6_security.py::Phase6SecurityTests::test_debug_logging_traceback_cancellation_retry_redaction PASSED [ 92%]
tests/test_phase6_security.py::Phase6SecurityTests::test_secret_serialization_nested_repr_and_job_state PASSED [100%]

=========================== short test summary info ============================
SKIPPED [1] tests/test_phase5_ytdlp_compat.py:12: yt-dlp not installed in this environment
======================== 12 passed, 1 skipped in 0.06s =========================
```

Separate LXC 261 compatibility command:

```bash
/root/edgecourse-research/venv/bin/python -m pytest tests/test_phase5_ytdlp_compat.py -v -rs
```

Output:

```text
============================= test session starts ==============================
platform linux -- Python 3.13.5, pytest-9.2.0, pluggy-1.7.0 -- /root/edgecourse-research/venv/bin/python
cachedir: .pytest_cache
rootdir: /root/offline_impl
collecting ... collected 1 item

tests/test_phase5_ytdlp_compat.py::Phase5YtdlpCompatTests::test_pinned_hlsfd_receives_key_without_info_dict_secret PASSED [100%]

============================== 1 passed in 0.21s ===============================
```

## Phase 1 real fixtures

Sanitized fixtures are stored at `offline_impl/tests/fixtures/sanitized_rsc_fixtures.json`, generated offline from previously saved EdgeCourseBD course HTML in LXC 261. Courses included: 152 (27 selected of 27), 536 (16 selected of 473), 362 (15 selected of 2275), 570 (17 selected of 2342). Links are reduced to provider-host shapes; titles and real provider IDs are omitted. Tests verify mixed providers (VidInfra/YouTube/Vimeo), multiple indicators (video/exam/pdf/redirect and others present in fixtures), ordering by original `order_index`, no duplicates in real fixtures, and duplicate detection on a synthetic duplicate case.

## Phase 2 trust-boundary audit

Path: trusted session provider -> `EnrollmentProofIssuer.issue(enrollment_id, tutorial)` -> issuer internally calls `session_provider.evidence_for(...)` -> issuer validates enrollment membership, lesson-load evidence, and provider host -> issuer MACs payload with issuer-held key -> `EnrollmentProofVerifier.verify(...)` checks issuer, MAC, expiry, session binding, and tutorial binding -> `ProviderRouter.route(...)` requires verification for non-demo tutorials before returning a VidInfra route.

Audit evidence: `test_phase2_audit.py` verifies no protected route without proof, valid proof succeeds, wrong session fails, routing source contains verifier and compatibility gates, and `ytdlp_hls.py` contains the compatibility gate and no `hls_aes` info-dict secret path. Cookie Master/session acquisition remains only a trusted session-evidence provider boundary and is not coupled to VidInfra/KMS logic.

Limitation: Python cannot protect the MAC key from hostile in-process introspection. The implementation protects it from ordinary application access by name mangling and no accessor.

## Phase 5 compatibility record

Pinned yt-dlp version: `2026.11.23`. `compat.check_ytdlp_compatibility()` compares `yt_dlp.version.__version__` to the pin and checks `HlsFD.FD_NAME == "hlsnative"` plus `FragmentFD.decrypter` and `FragmentFD._prepare_url` presence when classes are available. `ProviderRouter` calls the compatibility check before returning a VidInfra route; `make_vidinfra_hls_fd_class()` also calls it before subclass creation. Compatibility failure raises `CompatibilityError`; there is no stock-downloader fallback branch.

Overridden HlsFD methods: `VidInfraHlsFD.__init__` stores runtime `JobKeyCache` and job ID on the downloader instance; `VidInfraHlsFD.decrypter(info_dict)` wraps `super().decrypter(info_dict)`. Runtime key delivery: when an AES-128 fragment lacks `KEY`, the wrapper gets key material from `JobKeyCache.get(job_id, key_uri)`, validates AES-128 length, sets the runtime fragment `decrypt_info["KEY"]`, and delegates to yt-dlp's decrypter. The serializable `info_dict` is not modified and contains no `hls_aes` secret. Mocked HLS success is not reported as real VidInfra compatibility.

## Phase 6 security evidence

Phase 6 command:

```bash
/tmp/edgecourse-pytest-venv/bin/python -m pytest tests/test_phase6_security.py -v
```

Output:

```text
============================= test session starts ==============================
platform linux -- Python 3.12.3, pytest-9.2.0, pluggy-1.7.0 -- /tmp/edgecourse-pytest-venv/bin/python
cachedir: .pytest_cache
rootdir: /home/hatch/workspace/edgecoursebd-research/offline_impl
collecting ... collected 2 items

tests/test_phase6_security.py::Phase6SecurityTests::test_debug_logging_traceback_cancellation_retry_redaction PASSED [ 50%]
tests/test_phase6_security.py::Phase6SecurityTests::test_secret_serialization_nested_repr_and_job_state PASSED [100%]

============================== 2 passed in 0.02s ===============================
```

Confirmed by tests: secrets do not leak through debug logs, tracebacks, nested representations, job-state serialization, temporary filenames, cancellation errors, or retry errors in the covered cases. Python zeroization remains best-effort only; the guarantee is no intentional persistence, logging, or serialization.

## Additional Phase 5 key-fetch guard check

`VidInfraHlsFD.decrypter()` now delegates through `wrap_decrypter()`. For every AES-128 fragment, the wrapper obtains key material from the job-scoped runtime cache and sets `decrypt_info["KEY"]` before calling the parent decryptor. If the cache cannot supply a valid 16-byte key, it raises `VidInfraKeyCacheMiss` and does not call the parent decryptor, so `FragmentFD`'s ordinary key-fetch path cannot trigger for VidInfra KMS URLs.

Offline evidence: local pytest collected 18 tests (16 passed, 2 skipped locally because yt-dlp is not installed locally). LXC 261 ran `tests/test_phase5_ytdlp_compat.py tests/test_phase5_key_guard.py`: 6 passed, including cache-miss never triggers parent key fetch with `ydl.urlopen` replaced by a forbidden recorder. No live requests were made.

## Archived test evidence

Complete updated outputs are archived with the implementation record:

- `test-evidence/local_pytest_2026-12-04.txt`: local pytest, 18 collected, 16 passed, 2 skipped because yt-dlp is not installed locally.
- `test-evidence/lxc261_pytest_2026-12-04.txt`: LXC 261 compatibility/key-guard pytest, 6 passed.

Phases 1-6 are ready for closure subject to final source-code review. No further architectural changes are to be made unless source review identifies a concrete defect. Phase 7 remains unstarted and unauthorized; Phase 8 remains separately gated.

## Outstanding limitations

- Real VidInfra KMS compatibility is unverified; Phase 5 proves only pinned yt-dlp HlsFD key-delivery mechanics with a mock key provider.
- Enrollment API shape remains unverified; Phase 2 uses a trusted session-provider interface, not a live EdgeCourseBD API implementation.
- `cfg.key` rotation/cross-library scope and KMS timestamp/replay policy remain unverified.
- Exams, live classes, materials, captions, and >720p handling remain outside Phases 1-6.
- Python secret zeroization and MAC-key protection are limited against hostile in-process introspection.

## Exact proposed Phase 7 scope

Phase 7, only if separately approved: use enrolled lesson 40659 with a valid session-bound enrollment proof; implement the live VidInfra signer behind the existing signer interface; perform one authorized signed KMS key-retrieval test; assert HTTP status and AES-128 key length only; discard key material; do not download media; do not log or persist player secrets, signatures, nonces, key bytes, cookies, or tokens. Phase 8 media download remains separately gated.

## Final source review addendum (2026-12-04)

The final source-code review is recorded in `REVIEW_2026-12-04.md`. It found
and fixed three concrete defects (JobKeyCache stale-key resurrection on
invalidation during an in-flight fetch; RedactingFilter leaking
`logger.exception()` tracebacks; player parser accepting non-`cfg.key`
fields and missing cfg-only configs), each with a regression test that failed
before and passes after the fix. Local suite after fixes: 21 tests ran, 19
passed, 2 skipped (yt-dlp not installed locally); output archived at
`test-evidence/review_unittest_2026-12-04.txt`. The pinned re-run is now
done: a local venv with yt-dlp 2026.11.23 ran the full suite with 21
passed and 0 skipped, including both Phase 5 pinned compatibility tests
against the changed `hls.py`; output archived at
`test-evidence/pinned_local_unittest_2026-12-04.txt`. Same-environment
replication in LXC 261 remains optional redundancy. Phase 7 remains
unstarted and unauthorized; Phase 8 remains separately gated.
