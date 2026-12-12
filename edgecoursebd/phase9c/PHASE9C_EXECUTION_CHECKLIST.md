# EdgeCourseBD Phase 9C Execution Checklist

Date: 2026-12-04
Status: submitted for review. Execution is not authorized yet.

## Selection evidence

- Phase 9A catalog tutorial fields are: `blocked_reason`, `eligibility`, `indicator`, `is_demo`, `link_fields`, `locator_sha256`, `order_index`, `path`, `provider_kind`, `provider_url`, `title`, `tutorial_id`.
- The catalog does not contain reliable duration or size metadata. No shortest/smallest claim is made.
- Deterministic selection rule: first non-demo `eligible_supported` entry in Phase 9A catalog order.
- Selected job:
  - Enrollment ID: `226`
  - Tutorial ID: `173517`
  - Provider: `vimeo`
  - Job ID / idempotency key: `73fe0a0aab87684a9bd249ef2826a5dbd680b042d295c5bec08eee106b0a3dd4`
  - Reason: reproducible first eligible non-demo entry; no duration/size metadata exists to support a size-based choice.

## Single-job boundary

The execution command names one exact job ID. The Phase 9C runner selects exactly one manifest entry by idempotency key and fails closed if zero or multiple entries match. It does not invoke a general manifest queue processor.

## Credential boundary

No enrollment proof, session cookie, browser profile, authentication token, or course-session secret is passed to yt-dlp. Fresh proof issuance/verification stays in the orchestrator/session-provider boundary. The yt-dlp subprocess receives only argv, controlled environment, output template, and the validated provider entry URL.

## Exact command for review

Run in LXC 261 after explicit Phase 9C execution approval and after sanitized enrollment evidence is prepared:

```bash
cd /root/edgecourse-research
/root/edgecourse-research/venv/bin/python phase9c/run_single_job.py \
  --catalog /root/phase9a_run/EdgeCourseBD/course-catalog.json \
  --manifest /root/phase9a_run/EdgeCourseBD/download-manifest.json \
  --job-id 73fe0a0aab87684a9bd249ef2826a5dbd680b042d295c5bec08eee106b0a3dd4 \
  --evidence /root/phase9c_run/enrollment-evidence.json \
  --output-root /root/phase9c_run/output \
  --max-attempts 2
```

Configuration:
- Concurrency: 1 job only.
- yt-dlp: pinned `2026.11.23`, verified before execution.
- Retry: Phase 9B bounded transient-only policy, max attempts 2, fresh authorization before each attempt.
- Partial output: preserve partial state and stop; no automatic resume during Phase 9C.
- Evidence: sanitized IDs, provider kind, status transitions, byte count, SHA-256, ffprobe status, failure class. No provider URL query values, cookies, tokens, proofs, session bindings, or media content in archived evidence.

## Completed-job skip verification

If the job completes, the runner immediately reruns the same job ID once and records:
- skip result status;
- output size before and after;
- SHA-256 before and after;
- unchanged boolean.

Acceptance requires `skipped_completed`, unchanged size/hash, existing output preserved, and no duplicate completed history entry beyond the skip record.

## Limitations retained

- A successful download demonstrates one provider path works. It does not establish that every CDN destination is safe or independently allowlisted.
- ffprobe validation is optional and does not establish authenticity or authorization.
- Bulk execution remains unauthorized.
