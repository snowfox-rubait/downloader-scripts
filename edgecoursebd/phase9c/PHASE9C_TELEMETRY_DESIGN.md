# EdgeCourseBD Sanitized yt-dlp Failure Telemetry Design Proposal

Date: 2026-12-04
Status: proposal only. Phase 9B is closed; this is a separately reviewed change. No implementation or live execution is authorized.

## 1) Verdict

Conditional accept a telemetry-only change that persists allowlisted failure facts while preserving Phase 9B authorization, retry, URL-validation, and subprocess behavior. Reject raw stdout/stderr persistence.

## 2) Why

Phase 9C failed with only `failed_permanent` preserved. The missing exit code and stderr category made root-cause analysis impossible. The fix is not more logging; it is narrower logging: fixed categories derived in memory, with raw provider output discarded after classification.

Failure modes to avoid:
- Raw stderr can contain provider URLs, query values, signed links, cookies, tokens, filesystem paths, or exception text.
- Free-form error strings become an exfiltration channel through state/history/evidence.
- Inferred categories can be mistaken for observed facts unless fields are separated.
- HTTP status and transfer-started flags are unreliable if parsed loosely from arbitrary output.

## 3) Established alternative and tradeoffs

Use structured telemetry with an allowlist schema, similar to production job systems that store error codes rather than raw tool output.

Proposed persisted fields:
- `yt_dlp_exit_code`: integer or null when no subprocess ran.
- `failure_stage`: one of `authorization`, `url_validation`, `version_check`, `extraction`, `download`, `output_verification`, `state_handling`, `unknown`.
- `error_category`: one of `auth_required`, `forbidden`, `not_found`, `rate_limited`, `network_transient`, `provider_unavailable`, `unsupported_url`, `extractor_error`, `timeout`, `output_missing`, `unknown`.
- `http_status_class`: one of `2xx`, `3xx`, `4xx`, `5xx`, `unknown`, persisted only when a numeric HTTP status is reliably parsed from a fixed yt-dlp error pattern.
- `transfer_started`: boolean or `unknown`, persisted only when reliably inferred from final/partial file presence or a fixed progress marker; otherwise `unknown`.
- `classification_basis`: one of `observed_exit_code`, `observed_file_state`, `parsed_http_status`, `stderr_marker`, `none`.
- `observed`: object containing only directly observed facts such as exit code, timed_out boolean, final_file_present boolean, partial_file_present boolean.
- `inferred`: object containing stage/category/http_status_class/transfer_started when derived.

Unknown errors remain `unknown`. No arbitrary exception text is persisted.

Tradeoffs:
- Less diagnostic detail than raw stderr, but safe for state/history/evidence.
- Some provider failures will remain `unknown`; that is preferable to leaking secrets or guessing.
- Category mapping must be conservative and version-pinned to yt-dlp 2026.11.23 output patterns.

## Affected files if approved

- `phase9b/orchestrator.py`: add telemetry derivation from `RunResult` in memory; persist only allowlisted fields in state/history.
- `phase9b/test_phase9b.py`: add synthetic hostile-output tests.
- `phase9c/run_single_job.py`: print only sanitized telemetry fields already present in state/history.
- `PHASE9B_CLOSURE_REPORT.md` or a new telemetry addendum: document that Phase 9B behavior is preserved and telemetry is additive.

No changes to Phase 7, Phase 8, VidInfra/KMS, Telegram, provider selection, retry policy, URL allowlists, subprocess argv, environment, timeout, or authorization logic.

## Test plan

Synthetic hostile-output tests must prove secrets cannot leak through logs, exceptions, state, history, or evidence:
- Fake runner returns stderr containing fake cookie/token/proof/session-binding/provider URL query values; assert none appear in state/history/printed evidence.
- Fake runner returns unknown stderr; assert category remains `unknown`.
- Fake runner returns fixed HTTP 403 marker; assert only `http_status_class: 4xx` and allowlisted category persist.
- Fake runner returns timeout; assert stage/category reflect timeout without raw output.
- Fake runner creates partial file then fails; assert transfer_started is observed from file state and partial handling remains unchanged.
- Authorization failure test still proves subprocess is not created.
- Regression: Phase 1-6, Phase 9A, Phase 9B offline tests pass.

## Security considerations

- Treat yt-dlp stdout/stderr as untrusted hostile input.
- Never persist raw stdout/stderr, exception reprs, provider URLs, query values, cookies, tokens, proofs, session bindings, key material, or arbitrary file paths beyond existing relative output paths.
- Derive categories through fixed marker matching in memory; discard raw text immediately after classification.
- Keep state/history schema allowlisted; reject unknown telemetry keys.
- Distinguish observed facts from inferred classifications in field names and documentation.
- Preserve fail-closed behavior: telemetry derivation failure must not change retry/authorization outcome; it should record `unknown` telemetry and continue existing failure handling.

## 4) What would change the verdict

Approve implementation only as a separately reviewed telemetry change with the hostile-output tests above. A future live test still requires a separate proposal and explicit approval after telemetry is implemented and reviewed.
