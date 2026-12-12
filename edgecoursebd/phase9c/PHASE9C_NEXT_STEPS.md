# EdgeCourseBD Phase 9C Proposed Next Steps

Date: 2026-12-04
Status: proposal only. No implementation change or live execution is authorized.

## Recommended next step

Do not rerun the same job blindly. First approve a narrow offline evidence-design change proposal for future live tests: persist sanitized yt-dlp exit code and a redacted error category without storing provider URLs, query values, cookies, tokens, proofs, session bindings, or raw stderr that may contain sensitive values.

## Options requiring separate approval

1. Offline design review for sanitized failure telemetry in the Phase 9C runner/orchestrator boundary. This would be an implementation change and requires explicit approval because Phase 9B is closed.
2. A new controlled live test proposal for a different eligible lesson only after telemetry is improved and selection rationale is reviewed.
3. Provider-access investigation for Vimeo embed restrictions using browser observation only, with no download attempt, if rubait wants to determine whether Vimeo lessons are publicly downloadable or embed-restricted.

## Not recommended

- Retrying tutorial 173517 without new evidence.
- Passing EdgeCourseBD cookies or session material to yt-dlp.
- Treating the permanent classification as root-cause proof.
- Expanding to bulk downloads.
