# EdgeCourseBD Phase 9C Closure

Date: 2026-12-04
Status: Phase 9C controlled operational validation completed; one YouTube path verified, Vimeo unresolved.

## Successful YouTube result

- Enrollment: `226`
- Tutorial: `173522`
- Provider: YouTube
- Job ID: `747951046329e7a1cf1118debf9e137005d9df64155d9ce55ef5adca2412544c`
- Status: `completed`
- Attempt count: 1
- Output size: 966447670 bytes
- SHA-256: `017aebe89186ac3de8c6d086f5cffa943c6fae878abcb25838f01b5872495f2f`
- ffprobe result: `ok`
- Completed-job skip verification: second run returned `skipped_completed`; size and SHA-256 unchanged; completed history entries remained 1.

## Separate Vimeo failure

- Enrollment: `226`
- Tutorial: `173517`
- Provider: Vimeo
- Job ID: `73fe0a0aab87684a9bd249ef2826a5dbd680b042d295c5bec08eee106b0a3dd4`
- Status: `failed_permanent`
- Attempt count: 1
- Media output: none
- Root cause: undetermined from archived artifacts; yt-dlp exit code/stderr were not persisted in the first test.

The YouTube success and Vimeo failure are separate provider-path results. They must not be combined into a general provider-success claim.

## Limitations preserved

- No bulk reliability claim.
- No Vimeo success claim.
- No CDN destination safety guarantee; yt-dlp internal media CDN destinations are not independently allowlisted by the wrapper.
- ffprobe validation is optional media-parse evidence only; it does not establish authenticity or authorization.
- VidInfra/KMS remains blocked.
- Phase 9C closure does not authorize Phase 8, Telegram integration, bulk execution, Vimeo retries, VidInfra/KMS experiments, or further live tests.

## Evidence archive

Sanitized reports and test evidence are listed in `PHASE9C_EVIDENCE_SHA256.txt`. Checksums were regenerated and verified during closure. No implementation changes, provider requests, or additional downloads were made for closure.
