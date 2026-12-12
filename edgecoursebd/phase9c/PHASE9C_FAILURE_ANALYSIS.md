# EdgeCourseBD Phase 9C Failure Analysis

Date: 2026-12-04
Scope: offline analysis of existing artifacts only. No rerun, provider request, authentication change, or implementation change was made.

## 1. Exact failure stage

Failure occurred after selection, catalog/manifest hash verification, enrollment authorization, provider URL validation, and yt-dlp startup/version verification, at the yt-dlp invocation stage. Existing artifacts do not distinguish Vimeo extraction failure from media download failure inside that invocation.

Evidence:
- State/history record `failed_permanent`, attempt 1, `error_class: permanent`.
- That status is produced only after `adapter.download()` returns a non-success run result. Authorization failures produce `rejected_proof`; output-path failures produce `rejected_ineligible`; neither occurred.
- No final media file was produced, so output verification and completed-job skip were not reached.

## 2. Sanitized error classification and yt-dlp exit information

Available classification:
- Status: `failed_permanent`
- Error class: `permanent`
- Attempt: 1

Missing exit information:
- yt-dlp return code was not persisted.
- yt-dlp stdout/stderr were captured in memory by the runner but not archived in state/history.
- No sanitized stderr category, HTTP status, extractor name outcome, or provider error text is available in existing artifacts.

## 3. Origin

Undetermined.

The failure is downstream of orchestrator authorization and URL validation, inside the yt-dlp/Vimeo execution boundary. Existing artifacts cannot determine whether the cause was Vimeo access policy, yt-dlp extractor behavior, network/provider response, embed restrictions, or another provider-side condition.

## 4. Permanent classification correctness

Mechanically consistent with Phase 9B code, but not independently verifiable from archived evidence.

Phase 9B classifies a run as transient only when timed out, return code 75, or stderr contains a transient marker. Otherwise it records permanent. Because return code and stderr were not persisted, the analysis cannot confirm that the underlying failure truly lacked transient markers.

## 5. Partial/temp/state residue

Output directory contains only:
- `download-state.json` (254 bytes)
- `download-history.jsonl` (160 bytes)

No media file, `.part` file, temporary download file, duplicate output, or unexpected state entry remains. State contains only the selected job key with `failed_permanent`.

## 6. Manifest/catalog consistency

Consistent:
- Manifest enrollment: 226
- Manifest tutorial: 173517
- Manifest provider: vimeo
- Manifest status before execution: pending
- Catalog mapping: verified
- Catalog provider: vimeo
- Catalog eligibility: eligible_supported
- Catalog demo flag: false

## 7. Root-cause sufficiency

Existing evidence is insufficient to identify root cause.

Missing evidence:
- yt-dlp exit code
- sanitized yt-dlp stderr category or redacted stderr excerpt
- whether extraction produced formats before failing
- provider HTTP status class, if any
- whether failure occurred before or after media transfer began

No root cause is asserted.
