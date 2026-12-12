# EdgeCourseBD Telemetry Implementation Report

Date: 2026-12-04
Status: implemented offline only. No provider requests or live downloads occurred.

## Changed-file summary

- `phase9b/orchestrator.py`: added allowlisted telemetry derivation/validation and attached validated telemetry to non-completed yt-dlp run results after existing status/retry classification.
- `phase9b/test_phase9b.py`: added hostile-output, schema, provenance, partial-vs-transfer, and retry-independence tests.
- `test-evidence/phase9c_telemetry_unittest_2026-12-04.txt`: archived regression output.

## Final diff review

Diff is limited to telemetry derivation/validation, telemetry attachment on failure results, and tests. No changes were made to authorization, retry classification logic, URL validation, subprocess argv/environment/timeout, final status behavior, Phase 7, Phase 8, VidInfra/KMS, or Telegram.

Telemetry corrections implemented:
- `transfer_started: false` is never derived from absence of progress/partial files; validator requires authoritative `stderr_marker` provenance for false.
- `provenance: ["none"]` is exclusive.
- Provenance is validated against each inferred value.
- `yt_dlp_exit_code` must be integer or null; booleans are rejected.

## Test commands and results

```bash
python3 -m unittest phase9b/test_phase9b.py -v
PYTHONPATH=offline_impl python3 -m unittest discover -s offline_impl/tests
python3 -m unittest phase9/test_phase9.py
```

Results:
- Phase 9B telemetry suite: 7 tests OK.
- Phase 1-6 baseline: 22 tests OK, 2 skipped.
- Phase 9A baseline: 4 tests OK.

HTTP category clarification: `forbidden` is derived only from exact HTTP 403. Exact mappings are 401→`auth_required`, 403→`forbidden`, 404→`not_found`, 429→`rate_limited`, and 5xx→`provider_unavailable`. A generic 4xx without an exact mapped code keeps `error_category: unknown` while preserving `http_status_class: 4xx`.

## Sanitized example telemetry

```json
{
  "yt_dlp_exit_code": 1,
  "observed": {"timed_out": false, "final_file_present": false, "partial_file_present": true},
  "inferred": {
    "failure_stage": {"value": "unknown", "provenance": ["none"]},
    "error_category": {"value": "forbidden", "provenance": ["parsed_http_status"]},
    "http_status_class": {"value": "4xx", "provenance": ["parsed_http_status"]},
    "transfer_started": {"value": "unknown", "provenance": ["none"]}
  }
}
```

## Confirmation

No provider requests or live downloads occurred during implementation or verification. Further live testing requires separate approval.
