# EdgeCourseBD Sanitized yt-dlp Failure Telemetry Final Implementation Plan

Date: 2026-12-04
Status: final plan for separate implementation approval. No implementation or live execution is authorized.

## Refinements incorporated

1. Telemetry classification is independent from Phase 9B retry decisions. Existing retry eligibility, authorization, URL validation, subprocess argv/env/timeout, and final status remain authoritative. Telemetry is derived after the existing result is decided and must never change it, even if telemetry category differs.
2. Single `classification_basis` is removed. Each inferred field carries per-field provenance from an allowlisted evidence-source set.
3. `partial_file_present` is an observed file-state fact only. It does not prove `transfer_started`. `transfer_started` remains `unknown` unless a reliable progress event or equivalent fixed evidence establishes transfer.
4. Strict schema validation rejects unknown keys, arbitrary strings, invalid types, unexpected nested objects, exception objects, and arbitrary subprocess output during serialization.

## Schema

```json
{
  "yt_dlp_exit_code": 1,
  "observed": {
    "timed_out": false,
    "final_file_present": false,
    "partial_file_present": false
  },
  "inferred": {
    "failure_stage": {"value": "unknown", "provenance": ["none"]},
    "error_category": {"value": "unknown", "provenance": ["none"]},
    "http_status_class": {"value": "unknown", "provenance": ["none"]},
    "transfer_started": {"value": "unknown", "provenance": ["none"]}
  }
}
```

Allowlisted values:
- `failure_stage`: `authorization`, `url_validation`, `version_check`, `extraction`, `download`, `output_verification`, `state_handling`, `unknown`
- `error_category`: `auth_required`, `forbidden`, `not_found`, `rate_limited`, `network_transient`, `provider_unavailable`, `unsupported_url`, `extractor_error`, `timeout`, `output_missing`, `unknown`
- `http_status_class`: `2xx`, `3xx`, `4xx`, `5xx`, `unknown`
- `transfer_started`: `true`, `false`, `unknown` as JSON boolean true/false or string `unknown`
- `provenance`: list containing only `observed_exit_code`, `observed_file_state`, `parsed_http_status`, `stderr_marker`, `progress_event`, `none`

Strict validation rules:
- Top-level keys exactly: `yt_dlp_exit_code`, `observed`, `inferred`.
- `observed` keys exactly: `timed_out`, `final_file_present`, `partial_file_present`; all boolean.
- `inferred` keys exactly: `failure_stage`, `error_category`, `http_status_class`, `transfer_started`.
- Each inferred field is exactly `{value, provenance}`.
- Reject non-allowlisted strings, wrong types, extra keys, nested objects outside the schema, exception objects, bytes, and arbitrary subprocess output.

## Affected files if implementation is approved

- `phase9b/orchestrator.py`: add telemetry derivation/validation after existing result decision; persist only validated telemetry.
- `phase9b/test_phase9b.py`: add hostile-output, schema, provenance, retry-independence, and partial-vs-transfer tests.
- `phase9c/run_single_job.py`: print only validated telemetry fields from state/history.
- `PHASE9C_TELEMETRY_ADDENDUM.md`: document additive telemetry and preserved Phase 9B behavior.

## Test cases

- Hostile stderr contains fake cookie/token/proof/session binding/provider URL query; state/history/evidence contain none of those strings.
- Unknown stderr yields `unknown` stage/category/http/transfer with provenance `none`.
- Fixed HTTP 403 marker yields `http_status_class: 4xx`, provenance `parsed_http_status`, without raw stderr persistence.
- Partial file present yields `partial_file_present: true` but `transfer_started: unknown` absent progress evidence.
- Reliable progress marker yields `transfer_started: true`, provenance `progress_event`.
- Telemetry category differs from retry classification; existing Phase 9B status/retry result remains unchanged.
- Schema validator rejects unknown keys, arbitrary strings, invalid types, exception objects, and nested unexpected objects.
- Authorization failure still prevents subprocess creation.

## Regression commands

```bash
python3 -m unittest phase9b/test_phase9b.py -v
PYTHONPATH=offline_impl python3 -m unittest discover -s offline_impl/tests
python3 -m unittest phase9/test_phase9.py
```

## Restrictions preserved

No raw stdout/stderr persistence. No provider requests or live downloads. No Phase 7, Phase 8, VidInfra/KMS, or Telegram changes. No Phase 9B authorization, retry, URL-validation, or subprocess behavior changes.
