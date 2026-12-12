# EdgeCourseBD Phase 9C Clarification and Offline Review

Date: 2026-12-04
Status: submitted for approval. Execution is not authorized.

## Enrollment evidence

`enrollment-evidence.json` is a short-lived audit record produced immediately before execution from an authenticated browser check of the selected EdgeCourseBD enrollment/lesson. It is not a credential and contains no cookie, token, proof, password, authorization header, or session binding.

Required contents:
- `source`: `browser_authenticated_mycourses`
- `enrollment_id`: `226`
- `tutorial_id`: `173517`
- `provider_kind`: `vimeo`
- `observed_at`: Unix timestamp of the browser observation

Trust properties:
- The file does not contain an EnrollmentProof, MAC, session cookie, or reusable secret.
- The runner rejects stale evidence older than 300 seconds, mismatched enrollment/tutorial/provider, wrong source, or forbidden secret fields.
- The file cannot independently authorize a download. The Phase 9B orchestrator must still revalidate catalog mapping/eligibility, issue a fresh EnrollmentProof through the issuer, verify MAC/expiry/session binding, verify pinned yt-dlp version, validate the provider URL, and pass file-integrity checks before completion.
- Session binding is generated in-process by the runner and is not read from the evidence file.
- Residual trust: the evidence file is trusted only by provenance, meaning it must be generated in the execution step from the authenticated browser observation and consumed immediately. A preexisting or caller-fabricated file would violate the Phase 2 boundary and must not be used.

## Offline source review of phase9c/run_single_job.py

- Exact job-ID matching: `select_entry()` matches `idempotency_key` exactly and exits unless exactly one entry matches.
- Zero/multiple-match rejection: covered by the same exactly-one check.
- One-job enforcement: runner calls `orchestrator.run_entry(entry)` for the selected entry only; no manifest queue loop exists.
- Credential isolation: runner does not read cookies/tokens/proofs from evidence; forbidden evidence fields are rejected; yt-dlp receives only Phase 9B adapter argv/env/output template/provider URL.
- Retry authorization: Phase 9B orchestrator re-authorizes before each attempt; runner max attempts is bounded by `--max-attempts 2` in the approved command.
- Partial-output handling: `PartialGuardAdapter` rejects a download attempt if any `.part` file exists in the output root, preventing automatic resume during Phase 9C.
- Completed-job skip: after completion, runner records output size, SHA-256, and completed-history count before/after one rerun; acceptance requires unchanged values.
- Sanitized evidence: runner prints selected IDs/provider/job ID and result status/output/bytes/ffprobe/skip verification only. It does not print provider URLs, cookies, tokens, proofs, or session bindings.

## Catalog and manifest hashes

- Catalog SHA-256: `13860a919376ed7c1d4a3a61c3d185353844f1bfd7e1a04df31273495d3f7aae`
- Manifest SHA-256: `8ece109f3deb2a92f4909b45cb1ee174c22ada58ab724bcccebc928d2a5ddd0a`

## Initial state

Recorded before execution on 2026-12-04:
- `/root/phase9c_run`: absent
- `/root/phase9c_run/output`: absent
- `/root/phase9c_run/output/download-state.json`: absent

Therefore the selected job is not already completed, and a future completed result cannot be confused with a preexisting skip.

## Scope preserved

One Vimeo lesson, enrollment `226`, tutorial `173517`, maximum two attempts, one completed-job skip verification. No VidInfra/KMS, Phase 8, Telegram, bulk processing, or additional manifest entries.
