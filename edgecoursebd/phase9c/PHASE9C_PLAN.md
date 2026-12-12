# EdgeCourseBD Phase 9C Proposal

Date: 2026-12-04
Status: proposal only. No live download is authorized by this document.

## 1) Verdict

Conditional accept a single-job controlled operational validation after explicit approval. Phase 9C should test exactly one verified `eligible_supported` YouTube/Vimeo lesson through the closed Phase 9B orchestrator. It must not become bulk execution, VidInfra work, Phase 8 work, or Telegram integration.

## 2) Why

- Phase 9B is fake-tested only. Live provider execution, yt-dlp internal CDN behavior, and real final-file integrity remain untested.
- A single-job test bounds blast radius: one enrollment, one tutorial, one output file, one state transition chain.
- Fresh proof and eligibility revalidation are the authorization boundary. A stale manifest must not be treated as permission.
- Completed-job skip verification is part of correctness: rerunning the same job must not download again or overwrite the verified file.

## 3) Established alternative and tradeoffs

Use the closed Phase 9B orchestrator unchanged, with pinned yt-dlp `2026.11.23`, argv-array subprocess execution, `--ignore-config`, `--no-playlist`, provider-specific extractor restriction, controlled environment, output-root containment, atomic state, and append-only sanitized history.

Tradeoffs:
- yt-dlp internal media CDN destinations are not independently allowlisted by the wrapper. Entry URL validation and extractor restriction bound the request origin, but provider-controlled CDN redirects remain a residual limitation.
- ffprobe validation is optional and does not establish authenticity or authorization. It only checks that the output parses as media.
- A one-job live test proves operational viability for one provider path, not bulk reliability, rate-limit behavior, or long-term provider stability.

## Proposed test procedure

1. Select exactly one verified `eligible_supported` YouTube/Vimeo lesson from the Phase 9A catalog/manifest. Prefer the smallest/shortest eligible lesson available from catalog metadata; do not select VidInfra, unsupported, duplicate, or mapping-unverified entries.
2. Obtain fresh enrollment proof bound to the specific enrollment and tutorial through the trusted session-provider boundary. Verify MAC, expiry, session binding, mapping status, provider kind, single-item URL, and eligibility immediately before process creation.
3. Run exactly one download job through Phase 9B orchestration with concurrency 1, bounded attempts, and no bulk queue processing.
4. Verify output integrity: process exit success, final file inside output root, non-zero size, no `.part` completion, optional ffprobe status recorded.
5. Verify state/history: state records `completed` with byte count and relative output path; history is append-only and contains no cookies, tokens, proofs, session bindings, signatures, nonces, or key material.
6. Rerun the same job once to verify completed-job skip: no second download process should produce a new file or overwrite the verified file.
7. Archive sanitized evidence only: selected enrollment/tutorial IDs, provider kind, job status transitions, byte count, ffprobe status, failure class if any, and test commands. Do not archive provider URLs with query values, cookies, tokens, proofs, or media content.

## Failure handling

- Authorization, mapping, eligibility, version, or URL validation failure: stop before subprocess creation; record sanitized rejection.
- Transient provider/network failure: allow only the Phase 9B bounded retry policy; reauthorize before retry if proof expiry is crossed.
- Permanent provider failure: stop; do not try alternate URLs, headers, extractors, or providers.
- Partial output: record resumable state; do not mark complete. Any resume attempt beyond the approved single-job procedure requires separate approval.
- Unexpected multi-item extraction or out-of-root output: stop, preserve sanitized evidence, and treat as a Phase 9B defect requiring offline review.

## 4) What would change the verdict

- Approve Phase 9C execution only with explicit approval naming the one-job scope.
- Reject or defer if no eligible lesson can be selected without credential export, if fresh proof cannot be obtained, or if output/state verification cannot be performed without exposing secrets.
- Bulk execution requires another separate approval after Phase 9C evidence is reviewed.
