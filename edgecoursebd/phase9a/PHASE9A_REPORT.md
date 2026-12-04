# EdgeCourseBD Phase 9A Report

Date: 2026-12-04
Status: implemented and verified offline. No downloads, KMS requests, or Phase 8 work were performed.

## Implemented

- `phase9/catalog.py`
  - `EnrollmentCatalogProvider` / `StaticEnrollmentCatalogProvider`
  - `CourseHtmlProvider` / `SavedHtmlProvider`
  - title-aware `CatalogExtractor` reusing frozen resolver `decode_flight`, `find_course_object`, and `provider_kind`
  - total `EligibilityClassifier` via `classify()` with states `eligible_supported`, `blocked_unresolved_kms_auth`, `catalog_only_non_video`, `unsupported_provider`, and `mapping_unverified`
  - versioned catalog schema with `source_html_sha256`, mapping status/method, tutorial path titles, and locator redaction for non-eligible lessons
  - manifest generation only for verified `eligible_supported` lessons, with idempotency keys and sanitized output paths
- `phase9/cli.py`: catalog/manifest generation from saved course HTML only.
- `phase9/test_phase9.py`: resolver-equivalence, VidInfra redaction, hostile-title sanitization, classifier fail-closed tests.

## Verification

- Phase 9A tests: 2 passed.
- Phase 1-6 baseline: 22 tests ran, OK with 2 skipped locally because yt-dlp is not installed in the local environment.
- LXC 261 catalog generation from saved HTML:
  - Courses: 3
  - Manifest items: 158
  - `eligible_supported`: 158
  - `blocked_unresolved_kms_auth`: 1998
  - `catalog_only_non_video`: 585
  - `unsupported_provider`: 34
  - VidInfra locator leakage check: 0 occurrences of `player.vidinfra.com` in generated catalog.

Generated files in LXC 261 under `/root/phase9a_run/EdgeCourseBD/`:
- `course-catalog.json`
- `download-manifest.json`

## Boundary

Phase 9B download execution is not implemented or authorized by this report. Supported-provider downloads still require fresh enrollment proof at execution time and separate 9B approval.
