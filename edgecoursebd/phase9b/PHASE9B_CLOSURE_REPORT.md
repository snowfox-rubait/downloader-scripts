# EdgeCourseBD Phase 9B Closure Report

Date: 2026-12-04
Status: offline closure review complete. No live provider requests or downloads were made.

## Code locations

- `phase9b/orchestrator.py`: provider allowlists, single-item URL validation, fresh proof gate, pinned yt-dlp subprocess adapter, state/history handling.
- `phase9b/test_phase9b.py`: fake-downloader closure tests.
- `phase9/catalog.py`: Phase 9A eligibility classifier and manifest generation.

## Closure findings

- Single-item enforcement: entry URLs with playlist parameters/paths are rejected before subprocess creation; adapter argv includes `--no-playlist` and provider-specific `--use-extractors`.
- Provider/redirect enforcement: entry URL hostname validation is enforced in both orchestrator authorization and adapter download boundary. Approved entry hosts are YouTube/Vimeo only. Legitimate media CDN hosts are reached internally by yt-dlp after provider extraction; redirect destinations inside yt-dlp cannot be independently allowlisted offline, so generic extractor fallback is disabled and unsupported entry destinations fail closed.
- File integrity: completion requires process success, final file inside output root, non-zero size, and exclusion of `.part` files. Optional ffprobe status is recorded when ffprobe is available. Completed verified files are skipped and protected by `--no-overwrites`.
- Authorization: failures occur before subprocess creation in tests. Proof expiry is covered by verifier tests; orchestrator re-authorizes before each attempt.

## Test-to-requirement mapping

- Success/skip/state: `test_success_skip_and_state`
- Authorization prevents subprocess: `test_auth_failure_prevents_subprocess`
- Transient retry/cancellation-resume: `test_transient_retry_and_timeout_resumable`
- Provider/redirect/malicious URLs: `test_provider_redirect_and_malicious_url_validation`
- Playlist/version/proof-expiry/redaction/atomicity/hostile argv: `test_playlist_version_proof_expiry_redaction_atomicity_and_hostile_argv`
- Output containment/env isolation: `test_output_containment_and_env_isolation`

## Test results

- Phase 9B: 6 tests passed.
- Phase 1-6: 22 tests OK, 2 skipped locally.
- Phase 9A: 4 tests OK.
- Complete output archived at `test-evidence/phase9b_closure_unittest_2026-12-04.txt`.

## Remaining limitations

- yt-dlp internal redirect/media CDN destinations are provider-controlled and cannot be independently validated without live network observation or a custom networking layer.
- ffprobe validation is optional and recorded as status only; it does not prove provider authenticity.
- Live supported-provider execution remains separately gated.
