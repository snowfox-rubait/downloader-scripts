# Phase 9A Schema

`course-catalog.json`:
- `schema_version`: 1
- `generated_at`: UTC ISO-8601 timestamp
- `courses[]`: `enrollment_id`, `public_course_id`, `title`, `mapping_status`, `mapping_method`, `source_html_sha256`, `tutorials[]`
- `tutorials[]`: `order_index`, `tutorial_id`, `title`, `path[]`, `indicator`, `is_demo`, `provider_kind`, `eligibility`, `blocked_reason`, `link_fields`, `provider_url` only for `eligible_supported`, otherwise `locator_sha256` when a locator exists.

`download-manifest.json` entries are plans, not authorization credentials. Each entry carries `requires_fresh_proof` for non-demo lessons. Phase 9B must independently obtain fresh enrollment proof and revalidate provider eligibility at execution time before any download.
