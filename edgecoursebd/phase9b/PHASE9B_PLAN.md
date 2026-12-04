# EdgeCourseBD Phase 9B Execution Proposal

Date: 2026-12-04
Status: proposal only. This document does not authorize implementation, real downloads, KMS requests, Phase 8 work, or Telegram integration.

## 1) Verdict

Conditional accept Phase 9B implementation after approval of this proposal. Phase 9B should execute only `eligible_supported` YouTube/Vimeo manifest entries from Phase 9A, with fresh enrollment proof and eligibility revalidation immediately before each job. VidInfra remains `blocked_unresolved_kms_auth` and must never enter the downloader adapter.

## 2) Why

- A Phase 9A manifest is a plan, not an authorization credential. Public RSC links and stale catalogs cannot prove current enrollment.
- Enrollment proofs are short-lived and session-bound. Execution must re-issue/verify proof immediately before job start, and again if a retry crosses proof expiry.
- Provider eligibility can drift. Catalog generation, manifest generation, and execution are separate trust points; execution must revalidate provider kind, mapping status, duplicate state, and blocked states.
- Subprocess isolation is required. yt-dlp can hang, spawn ffmpeg, write partial files, or fail provider-specifically; in-process execution would couple those failures to the orchestrator.
- Shell interpolation is unacceptable. URLs, titles, and output paths are attacker-influenced strings; argv-array execution and sanitized output templates are mandatory.
- Resume/cancellation are correctness features, not conveniences. Partial files, duplicate downloads, and ambiguous completion states are the main failure modes.

## 3) Established alternative and tradeoffs

Use pinned yt-dlp `2026.11.23` as an argv-array subprocess per job, with yt-dlp continue/resume and download-archive mechanics where they fit. The wrapper owns proof revalidation, eligibility revalidation, idempotency, bounded concurrency, state/history, cancellation, and final-file verification.

Tradeoffs:
- Subprocess isolation loses in-process hooks, but Phase 9B excludes VidInfra secrets, so the in-process VidInfra boundary is not needed.
- yt-dlp archive IDs do not encode EdgeCourseBD enrollment/tutorial identity; wrapper state must key completion by Phase 9A idempotency key.
- Default concurrency 1 is slower but safest for provider rate limits, disk pressure, and proof expiry. Higher concurrency requires explicit configuration and a hard cap.
- Telegram forwarding remains out of scope; completed-download events can be consumed later without coupling delivery policy to execution correctness.

## Proposed architecture

### Inputs

- Phase 9A `course-catalog.json`
- Phase 9A `download-manifest.json`
- Execution config: max jobs, concurrency cap, retry budget, output root, dry-run flag.

### Execution gate per job

1. Load manifest entry and catalog tutorial.
2. Reject unless catalog eligibility is `eligible_supported`, provider is YouTube/Vimeo, mapping status is `verified`, and tutorial ID is not duplicated.
3. For non-demo lessons, obtain fresh enrollment proof through the trusted session-provider boundary and verify it immediately before process spawn.
4. Revalidate provider eligibility from catalog data; never trust manifest `status` alone.
5. Check idempotency state: skip completed jobs with verified final file; resume partial jobs only through yt-dlp continue behavior.
6. Spawn pinned yt-dlp with argv array, no shell, bounded timeout, process-group cancellation.
7. On success, verify final file exists and is non-zero; record byte count and optional ffprobe metadata.
8. Persist state atomically and append history events without proof/session/provider-secret fields.

### State and history

- `download-state.json`: atomic current state by idempotency key.
- `download-history.json`: append-only events with attempt, status, timestamps, relative output path, byte count, redacted error class.
- Statuses: `pending`, `running`, `completed`, `failed_transient`, `failed_permanent`, `cancelled_resumable`, `skipped_completed`, `rejected_ineligible`, `rejected_proof`.

### Retry and cancellation

- Retry only transient provider/network failures, with bounded attempts and backoff.
- Do not retry proof failures, mapping failures, unsupported providers, VidInfra entries, compatibility failures, or deterministic yt-dlp argument errors.
- Cancellation terminates the subprocess group, records `cancelled_resumable` when partial output remains, and never marks partial output complete.

## Test plan

Fake-downloader tests must pass before any real download:

- Success: fake process writes final file; state becomes `completed`.
- Duplicate skip: completed idempotency key with verified file does not spawn a process.
- Resume: partial file remains; next run resumes and completes without duplicate final files.
- Cancellation: fake long-running process is terminated; state becomes `cancelled_resumable`.
- Transient retry: first attempt fails transiently, second succeeds within budget.
- Permanent failure: auth/proof/unsupported/VidInfra entries reject before process spawn.
- Proof expiry: proof verification is called again before retry crossing expiry.
- Version gate: yt-dlp version mismatch fails closed before first job.
- Argument safety: hostile URL/title/output strings remain argv elements, never shell text.
- State atomicity: interrupted state write does not corrupt prior state.
- Redaction: state/history contain no cookies, tokens, proofs, session bindings, signatures, nonces, or key material.
- Phase 1-6 and Phase 9A baselines still pass unchanged.

## Live-test boundary

After fake-downloader tests pass, a separate approval may authorize one live supported-provider lesson download. That test must verify final file integrity and history output, then stop. Bulk execution requires another explicit approval with job limits.

## 4) What would change the verdict

- Approve implementation if the execution gate, subprocess boundary, retry/cancellation model, and fake-downloader test plan above are accepted.
- Reject or defer if fresh proof cannot be obtained without credential export, if yt-dlp version pinning cannot be enforced, or if cancellation/resume tests cannot prove partial-file safety.
- Reopen VidInfra only under the existing Phase 7 reopening criteria, with separate approval.
