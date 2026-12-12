# EdgeCourseBD Phase 9C Second Test Final Checklist

Date: 2026-12-04
Status: submitted for separate execution approval. No execution is authorized yet.

## Selected job

- Enrollment: `226`
- Tutorial: `173522`
- Provider: YouTube
- Job ID: `747951046329e7a1cf1118debf9e137005d9df64155d9ce55ef5adca2412544c`
- Output root: `/root/phase9c_run2/output`
- Maximum attempts: 2

## Telemetry confirmation

Offline telemetry tests confirm generic HTTP 4xx cannot become `forbidden` without exact status evidence. Exact mappings only: 401→`auth_required`, 403→`forbidden`, 404→`not_found`, 429→`rate_limited`, 5xx→`provider_unavailable`. A synthetic HTTP 418 case preserves `http_status_class: 4xx` with `error_category: unknown`.

## Hashes and runner verification

- Catalog SHA-256: `13860a919376ed7c1d4a3a61c3d185353844f1bfd7e1a04df31273495d3f7aae`
- Manifest SHA-256: `8ece109f3deb2a92f4909b45cb1ee174c22ada58ab724bcccebc928d2a5ddd0a`

The runner verifies both hashes before loading/selecting the job and aborts on mismatch before any downloader subprocess.

## Initial state

Recorded before execution:
- `/root/phase9c_run2`: absent
- `/root/phase9c_run2/output`: absent
- `/root/phase9c_run2/output/download-state.json`: absent

The selected job is not already completed.

## Exact execution command for review

```bash
cd /root/edgecourse-research
export PATH=/usr/local/bin:/usr/bin:/bin
/root/edgecourse-research/venv/bin/python phase9c/run_single_job.py \
  --catalog /root/phase9a_run/EdgeCourseBD/course-catalog.json \
  --manifest /root/phase9a_run/EdgeCourseBD/download-manifest.json \
  --job-id 747951046329e7a1cf1118debf9e137005d9df64155d9ce55ef5adca2412544c \
  --catalog-sha256 13860a919376ed7c1d4a3a61c3d185353844f1bfd7e1a04df31273495d3f7aae \
  --manifest-sha256 8ece109f3deb2a92f4909b45cb1ee174c22ada58ab724bcccebc928d2a5ddd0a \
  --evidence /root/phase9c_run2/enrollment-evidence.json \
  --output-root /root/phase9c_run2/output \
  --max-attempts 2
```

## Confirmations

- Fresh authorization is performed before each attempt by the Phase 9B orchestrator.
- Credentials remain outside yt-dlp: no EdgeCourseBD cookies, proofs, tokens, session bindings, or browser profile are passed to the subprocess.
- Partial downloads are not automatically resumed: the Phase 9C partial guard stops if a `.part` file exists.
- Phase 9B authorization, retry behavior, URL validation, subprocess argv/environment/timeout, and final status behavior are preserved.
- Tutorial 173517 will not be retried. No bulk downloads, VidInfra/KMS, Phase 8, Telegram, alternate extraction, or additional manifest entries are authorized.
