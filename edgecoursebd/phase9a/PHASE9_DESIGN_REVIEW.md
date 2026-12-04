# EdgeCourseBD Phase 9 Design Review

Date: 2026-12-04
Status: design draft for approval. No Phase 9 code, live discovery, KMS request, or media download is authorized by this draft.

## Closure checks performed

- Phase 7 SHA-256 manifest verified against the nine archived files, including corrected `phase7/execute.py` digest `8531acd180bdeedc01defb566b2494f93288cf8ce896beb9d565cdb27d5c86ab`.
- Snapshot copies under `commit_snapshot/edgecoursebd/phase7_archive/` match the source archive files byte-for-byte.
- Phase 1-6 baseline rerun locally: 22 tests ran, 20 passed, 2 skipped because yt-dlp is not installed in this environment.
- Local snapshot-sync record still lists only Phase 1-6 commits `bdad49871e34b676b4b816d1b00eb7b7cef930ef` and `6b31fdd3f033010cc3e41c9cac4aaef5b36ec89b`. No Phase 7 archive commit SHA or `edgecourse-phase7-frozen` tag is recorded locally yet.

## 1) Verdict

Conditional accept Phase 9, split into 9A catalog/manifest and 9B supported-provider download execution. Do not start live discovery or downloads until the Phase 7 archive commit/tag gate is closed and the enrollment-catalog contract below is approved.

## 2) Why

- Current session boundary cannot enumerate enrollments. `TrustedSessionProvider.evidence_for(enrollment_id, tutorial_id)` assumes the enrollment ID is already known and a lesson load is being proven; `CookieMasterSessionProvider` is still a placeholder. Phase 9 needs a separate enrollment-catalog provider, not a reuse of the proof interface as a discovery API.
- Enrollment-to-public-course mapping is not a numeric rule. Sampled mappings include public 536 -> enrollment 226 and public 362 -> enrollment 364, while public 152 and enrollment 152 coincide for the sampled account. Mapping must be verified by authenticated course evidence plus tutorial fingerprint matching; sampled mappings are fixtures only.
- Existing resolver output is insufficient for a usable catalog. `TutorialRecord` carries IDs, order, path IDs, indicator, demo flag, provider kind/locator, and link-field names, but not course/section/module/lesson titles. File organization and human-readable catalog export need a title-aware catalog layer.
- Existing routing is the wrong shape for catalog classification. `ProviderRouter.route()` raises when a non-demo proof is absent and sends VidInfra through yt-dlp compatibility checks. Catalog generation needs a total, non-throwing eligibility classifier that marks VidInfra `blocked: unresolved_kms_auth` without touching compatibility, signing, KMS, or media paths.
- Public RSC exposure is not download authorization. Non-demo tutorial links are present in public payloads, but supported-provider downloads still require fresh enrollment proof at execution time. Proofs are short-lived and non-serializable, so a catalog or manifest must never be treated as standing download permission.
- Existing job state is not an orchestrator. `JobState` records only job/course/tutorial/status/redacted error/temp name. It has no attempt count, output path, provider, eligibility, timestamps, resume state, or idempotency key. Building queue/resume/cancellation from that alone invites duplicate downloads and partial-file corruption.
- Supported-provider value is real but minority. Structured samples found enrolled public courses 152: 21 VidInfra; 536: 338 VidInfra, 1 YouTube, 1 Vimeo; 362: 1639 VidInfra, 155 YouTube, 1 Vimeo. Phase 9B is worthwhile mainly after 9A quantifies eligible lessons per enrolled course.

## 3) Established alternative and tradeoffs

Use a thin catalog/manifest layer over the existing resolver, plus yt-dlp's established download archive, continue/resume, and output-template mechanics for YouTube/Vimeo. Run pinned yt-dlp as an argv-array subprocess per job for Phase 9B.

Tradeoffs:

- Subprocess isolation gives clean cancellation, bounded concurrency, and crash containment. It loses in-process hooks, but Phase 9 excludes VidInfra secrets, so the in-process VidInfra downloader boundary is not needed.
- yt-dlp archive/resume avoids reinventing fragment resume. The wrapper still owns enrollment proof revalidation, manifest idempotency, state/history, and final-file verification because yt-dlp archive IDs alone do not encode EdgeCourseBD enrollment/tutorial identity.
- Browser-mediated enrollment discovery is more fragile than an API provider, but the EdgeCourseBD enrollment API shape is unverified. Start with the approved browser/session-provider contract returning sanitized enrollment records; add an API provider only after its shape and token handling are verified without credential export.
- Telegram forwarding stays out of 9B acceptance. The downloader bot design keeps files on the home server; forwarding adds size, duplication, and delivery-policy questions that should consume completed-download events later, not block catalog/orchestration.

## Phase 9A: Course catalog and download manifest

### New boundaries

- `EnrollmentCatalogProvider.list_enrollments() -> tuple[EnrollmentRecord, ...]`: returns sanitized enrollment ID, course title, and optional public-course hint from an authenticated session. It must not return cookies, tokens, or provider secrets.
- `CourseHtmlProvider.get_course_html(public_course_id) -> str`: fixture/saved-HTML provider first; live public fetch is a later approved step.
- `CatalogExtractor`: title-aware walk reusing `decode_flight`, `find_course_object`, and `provider_kind` from the frozen resolver. It does not modify `resolver.py`. Contract tests compare tutorial order, IDs, indicators, demo flags, and provider kinds against `resolve_course_html` on fixtures to prevent drift.
- `EligibilityClassifier`: pure function over catalog tutorial plus mapping state. It never calls `ProviderRouter`, yt-dlp compatibility, player-config, signing, KMS, or network code.

### Catalog schema

`course-catalog.json` is versioned and local/private:

- `schema_version`, `generated_at`, `source_html_sha256` per course.
- Course: `enrollment_id`, `public_course_id`, `title`, `mapping_status` (`verified` or `mapping_unverified`), `mapping_method`.
- Tutorial: `order_index`, `tutorial_id`, `title`, `path` (section/module IDs and titles when present), `indicator`, `is_demo`, `provider_kind`, `eligibility`, `blocked_reason`, `link_fields`.
- Locator handling: supported YouTube/Vimeo tutorials store the canonical provider URL needed by yt-dlp; VidInfra and unsupported tutorials store only `locator_sha256` and provider kind, not full provider URLs/UUIDs.
- No cookies, tokens, session bindings, proofs, player secrets, signatures, nonces, or key material.

### Eligibility states

- `eligible_supported`: verified mapping, video indicator, YouTube/Vimeo provider. Download still requires fresh proof for non-demo lessons at execution.
- `proof_required`: reserved for manifest presentation when a supported non-demo lesson is selected before proof issuance; catalog generation itself does not issue proofs.
- `blocked_unresolved_kms_auth`: VidInfra video. Catalogued, never queued, never retried.
- `catalog_only_non_video`: PDF/exam/redirect/material/live or other non-video indicator.
- `unsupported_provider`: provider kind `other` or `none` for a video indicator.
- `mapping_unverified`: enrollment/public-course mapping not verified; no download manifest entry.
- `duplicate_tutorial_id`: duplicate tutorial ID in a course; fail that course's manifest generation closed until inspected.

### Manifest and naming

- Download manifest entries are generated only for `eligible_supported` tutorials in verified courses.
- Idempotency key: SHA-256 over enrollment ID, public course ID, tutorial ID, provider kind, and locator hash.
- Output path: `downloads/{enrollment_id}-{course_slug}/{order_index:04d}-{tutorial_id}-{lesson_slug}.%(ext)s`.
- Slugs are ASCII allowlisted, length-capped, and fall back to `untitled`; tutorial ID remains in every filename to prevent collisions. Path traversal characters never reach the filesystem.

### 9A acceptance tests

- Fixture catalogs for public courses 152/536/362/570 preserve order and provider/indicator counts against the resolver.
- Synthetic title/path fixtures produce stable catalog JSON, manifest entries, and filenames; hostile titles are sanitized.
- VidInfra tutorials classify as `blocked_unresolved_kms_auth` with a test double proving router/compatibility/KMS code is not invoked.
- Non-video, unsupported, duplicate-ID, and mapping-unverified cases fail closed as specified.
- Catalog redaction test finds no VidInfra UUID/full locator, cookie, token, proof, or session-binding fields.
- Phase 1-6 baseline still passes unchanged.

## Phase 9B: Supported-provider download orchestration

### Execution contract

- Input is a 9A manifest entry plus a fresh enrollment proof for non-demo lessons. Proof verification happens immediately before job start and again if a retry crosses proof expiry.
- Downloader adapter invokes pinned yt-dlp with an argv array, no shell. It verifies the yt-dlp version before the first job and fails closed on mismatch.
- Default concurrency is 1. Higher concurrency requires explicit configuration and remains bounded.
- Resume uses yt-dlp continue behavior and per-job output paths. Cancellation terminates the subprocess group and records `cancelled_resumable` when a partial file remains.
- Retries are bounded to transient provider/network failures. Auth/proof, unsupported-provider, mapping, and compatibility failures do not retry.
- Completion requires process success plus final file existence and non-zero size. Optional ffprobe duration/codec verification is recorded when available.
- State is split into atomic `download-state.json` and append-only `download-history.json` events: job key, attempt, status, timestamps, relative output path, byte count, redacted error class. No proof/session/provider-secret fields.

### 9B acceptance tests

- Fake-downloader tests cover success, duplicate skip, resume from partial, cancellation, transient retry, non-retryable auth failure, proof expiry/reissue, and state/history atomicity.
- A live test is limited to one enrolled supported-provider lesson after separate approval. It verifies final file integrity and history output, then stops.
- VidInfra manifest entries cannot enter the downloader adapter; a regression test proves the adapter rejects `blocked_unresolved_kms_auth` before process spawn.

## 4) What would change the verdict

- Approve 9A implementation after the Phase 7 archive commit/tag is recorded and the enrollment-catalog/mapping contract is accepted.
- Approve 9B only after 9A produces a verified catalog showing at least one eligible supported-provider lesson in an enrolled course and fake-downloader tests pass.
- Reject or defer 9B if catalog results show no eligible supported-provider lessons, if enrollment mapping cannot be verified without credential export, or if yt-dlp subprocess cancellation/resume tests cannot prove partial-file safety.
- Reopen VidInfra only under the existing Phase 7 reopening criteria: unredacted player asset, authorized browser-network observation, reliable authentication-contract documentation, or new evidence explaining the HTTP 403, each with separate approval.
