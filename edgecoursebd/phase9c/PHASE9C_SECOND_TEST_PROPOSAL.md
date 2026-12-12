# EdgeCourseBD Phase 9C Second Controlled Test Proposal

Date: 2026-12-04
Status: proposal only. No live execution is authorized.

## 1) Verdict

Conditional accept exactly one new controlled download test with improved telemetry enabled. Do not retry tutorial 173517.

## 2) Why

The first Phase 9C test improved failure handling evidence but did not demonstrate a successful live download. A second test should change the provider path and preserve single-job bounds so success or failure is interpretable.

Selection rationale:
- Deterministic next eligible non-demo entry after the failed Vimeo job in Phase 9A catalog order.
- Enrollment: `226`
- Tutorial: `173522`
- Provider: YouTube
- Job ID: `747951046329e7a1cf1118debf9e137005d9df64155d9ce55ef5adca2412544c`
- Rationale: avoids retrying 173517, tests the YouTube supported-provider path, and remains reproducible from catalog order. No duration/size claim is made because catalog metadata lacks reliable duration/size.

## 3) Established alternative and tradeoffs

Use the Phase 9B orchestrator with sanitized telemetry enabled, catalog/manifest hash verification, fresh enrollment proof, execution-time eligibility validation, pinned yt-dlp, concurrency 1, maximum two attempts, output integrity checks, state/history verification, and exactly one completed-job skip rerun if the download completes.

Tradeoffs:
- YouTube success would not prove Vimeo works; provider paths remain distinct milestones.
- Telemetry improves failure explanation but still cannot prove CDN destination safety.
- ffprobe remains optional media-parse evidence only.

## Scope if approved

- One YouTube lesson only: enrollment 226, tutorial 173522, job ID above.
- Output root: `/root/phase9c_run2/output` to avoid mixing with the failed first test state.
- Sanitized evidence only, including telemetry.
- Stop on authorization, mapping, URL, version, integrity, or permanent provider failure.

Excluded: tutorial 173517 retry, bulk processing, VidInfra/KMS, Phase 8, Telegram, additional manifest entries, authentication changes.

## 4) What would change the verdict

Explicit approval for this exact one-job YouTube test. Any other lesson, provider, output root, or attempt policy requires a revised proposal.
