# EdgeCourseBD VidInfra KMS Design Review

Date: 2026-12-04
Status: design review only. No HMAC signing implementation, no signed KMS attempt, and no downloader implementation is authorized by this document.

## Verdict

Conditional proceed to implementation planning only after the legitimate authorization source is accepted: VidInfra key retrieval must be gated by proof that the user is enrolled in the EdgeCourseBD course/lesson. The RSC resolver is viable and provider-independent. A stock yt-dlp invocation is not sufficient for VidInfra because KMS key requests require per-request HMAC headers.

## Architecture boundary

- RSC resolver: provider-independent. It parses EdgeCourseBD public course RSC payloads into ordered tutorial records: course public ID, section/module path IDs, tutorial ID, order/priority, `indicator`, `is_demo`, provider kind, provider locator shape, and non-video link fields. It must not fetch HLS keys, sign requests, or store playback credentials.
- Provider integrations: consume resolver records.
  - YouTube: delegate to yt-dlp's YouTube extractor.
  - Vimeo: delegate to yt-dlp's Vimeo extractor, subject to verification on sampled Vimeo tutorials.
  - VidInfra: small provider-specific integration for player-config resolution, HLS playlist parsing, and authorized KMS key retrieval.
- Enrollment gate: before VidInfra key retrieval for `is_demo=false` lessons, the implementation must have an enrollment proof for the EdgeCourseBD course/lesson. Public RSC exposure is enumeration evidence, not authorization.

## VidInfra HMAC request signing

Evidence source: public VidInfra player HTML/JS for lesson 40659, inspected statically. No signed KMS request was attempted in this design review.

- Credential source: the VidInfra player HTML config contains a per-player/per-video `key` value (`cfg.key`). `player.js` passes it to TenbytePlayer as `auth: { enabled: true, terces: cfg.key }`.
- Secret derivation: TenbytePlayer trims `terces` and reverses the string to derive the HMAC secret. The derived secret and `cfg.key` are sensitive playback credentials: memory-only, never logged, never persisted.
- Signing scope: the Shaka request filter signs only requests whose first URI hostname is exactly `kms.vidinfra.com`. Master/media playlist and segment CDN requests are not signed by this filter.
- Algorithm: HMAC-SHA256, hex-encoded signature.
- Signed message: `METHOD|pathname|query|timestamp|nonce`.
  - `METHOD`: uppercase HTTP method, default `GET`.
  - `pathname`: URL pathname only.
  - `query`: URL query string without the leading `?`; empty string when there is no query.
  - `timestamp`: Unix time in seconds as a decimal string.
  - `nonce`: client-generated random nonce, 24 characters by default.
- Headers sent to KMS: `X-Auth-Signature`, `X-Auth-Timestamp`, `X-Auth-Nonce`.
- Signature lifetime: per-request. Timestamp and nonce are generated at request time; signatures must not be cached or reused. The server acceptance window and replay policy are unverified. Player diagnostics treat clock skew above 120 seconds as a warning and above 600 seconds as breaking key requests, so the implementation should fail fast on large local clock skew and regenerate signatures for every KMS request.

## Challenge, nonce, session, and short-lived credentials

- No server-issued challenge was observed.
- The nonce is client-generated, not a server challenge.
- No session credential was observed in the tested player/master/media flow: no `common-access-token` issuance and no Set-Cookie from player, master playlist, or media playlist responses.
- Short-lived elements are the per-request timestamp/nonce/signature. `cfg.key` lifetime and rotation are unverified; treat it as short-lived playback material and refetch player config on authorization failure.
- Outstanding uncertainty: KMS may also validate replay cache, Referer/Origin, IP, user-agent, or other request properties. Referer/Origin alone were insufficient in earlier no-cookie tests, but combined server checks are not fully characterized.

## Legitimate authorization model

The implementation may use VidInfra's playback flow only for lessons the user is legitimately enrolled in.

- Required gate: an EdgeCourseBD enrollment proof for the course/lesson before VidInfra key retrieval on `is_demo=false` tutorials.
- Acceptable proof sources to design against: authenticated my-courses/enrollment mapping, or an explicit user-selected enrolled course/lesson verified against the authenticated account. The exact EdgeCourseBD API shape for enrollment proof remains unverified.
- `cfg.key` is a provider playback credential embedded in the player page. It is not a user password and must not be treated as proof of enrollment by itself.
- If enrollment proof is unavailable, the resolver may still return metadata, but the VidInfra integration must refuse key retrieval for non-demo lessons.
- Demo/free lessons may use the public playback path, still with secret redaction and per-request signing if KMS is involved.

## Credential handling and refresh

- Fetch player config just in time for one lesson/job after the enrollment gate passes.
- Keep `cfg.key` and the derived HMAC secret in memory only for that lesson/job; drop references immediately after key retrieval.
- Never write `cfg.key`, derived secret, signatures, nonces, key bytes, or full KMS query strings to disk or logs. Logs may contain header names, status codes, host/path shapes, key length, and redacted IDs only.
- Generate a fresh timestamp/nonce/signature for every KMS request.
- On KMS 403: refetch player config once, generate a fresh signature, retry once. If the retry also returns 403, fail the lesson as an authorization failure. Do not fall back to cookies, `common-access-token`, or raw `cfg.key` headers; those were not the observed mechanism.
- Cache only non-secret metadata: tutorial records, format lists, durations, and playlist shapes. Do not cache player config secrets across lessons.

## yt-dlp integration assessment

- yt-dlp generic extraction can resolve VidInfra master-playlist formats metadata-only.
- Stock yt-dlp cannot consume the encrypted HLS stream by itself because the AES-128 key URI points to KMS and KMS requires per-request HMAC headers.
- Passing static `http_headers` is not sufficient: the signature binds method, pathname, query, timestamp, and nonce for a specific KMS request and expires with the timestamp window.
- Required integration: a small VidInfra provider integration that:
  1. Resolves player config after the enrollment gate.
  2. Fetches and parses master/media playlists.
  3. Signs only KMS key GET requests.
  4. Validates the returned key length for AES-128.
  5. Supplies key material to the HLS decryption path without persisting it.
- Implementation uncertainty: whether yt-dlp exposes a clean hook for signed HLS key fetches in the target plugin architecture. If not, the provider integration must own HLS key fetching/decryption or use an in-process downloader path. A localhost key server is rejected by default because it widens secret exposure.

## Failure handling

- Expired/stale signature: regenerate timestamp/nonce/signature once with current time. If local clock skew is large, fail with a clock-skew error rather than retrying blindly.
- HTTP 403 from KMS: refetch player config once and retry once with a fresh signature. Second 403 fails the lesson as authorization failure; no alternate auth guessing.
- Malformed signature or missing auth config: fail closed as an implementation/player-contract error. Log only status, host/path shape, and header names.
- Unavailable key endpoint: bounded retry with backoff for the key GET only on timeout/5xx. After the bound, fail the lesson; playlist-level processing may skip that lesson only if the caller selected per-item skip behavior.
- Invalid key response: require AES-128 key length validation before use. Wrong length or non-200 status fails closed.
- Changed player implementation: contract checks must detect missing `cfg.key`, missing auth filter behavior, changed KMS hostname, changed header names, or changed signed-message shape. On contract mismatch, stop VidInfra key retrieval and report player-contract drift.
- Segment/decryption failure: fail the lesson; do not present partial output as success.

## Test plan

Use authorized enrolled lesson 40659 (public course 152, `is_demo=false`, `indicator=video`) only after the enrollment gate is implemented. Tests must not expose keys, tokens, signatures, nonces, or credentials in logs.

1. Resolver contract: lesson 40659 resolves with correct course ID, tutorial ID, order index, provider kind `vidinfra`, and non-video filtering remains correct.
2. Enrollment gate: non-demo VidInfra key retrieval is refused without enrollment proof and allowed only with proof.
3. Player-config contract: config contains a non-empty key field; logs show presence/length bucket only.
4. Playlist contract: master playlist yields 720p/480p variants; media playlist contains an AES-128 `EXT-X-KEY` KMS URI shape.
5. Key retrieval: signed KMS request returns HTTP 200 and a 16-byte AES-128 key; test asserts status and length only, then discards key material.
6. Format resolution: yt-dlp/provider integration returns the expected HLS formats without downloading media.
7. Negative auth tests: unsigned KMS request returns 403; stale timestamp fails; signature for a different path/query fails; missing player key fails closed.
8. Redaction test: scan logs and test artifacts for player key, derived secret, signature, nonce, key bytes, and full KMS query values; none may appear.
9. Clock-skew test: mocked large skew produces a clock error before KMS retry loops.
10. Player-drift test: fixture player HTML/JS with missing key/auth filter/KMS host change fails closed with a contract-drift error.

## Outstanding uncertainties

- KMS server timestamp acceptance window and replay-cache behavior.
- Whether KMS checks additional properties beyond HMAC headers, such as Referer/Origin, IP, or user-agent.
- `cfg.key` scope, lifetime, and rotation: per-video, per-library, or per-player-session.
- Whether every VidInfra video uses AES-128 KMS HMAC auth or some are clear/differently packaged.
- EdgeCourseBD enrollment-proof API shape and enrollment ID to public course ID mapping.
- yt-dlp hook viability for signed HLS key fetches without a custom downloader path.
- Caption/text-track availability beyond the sampled player config (`text_tracks` was null for lesson 40659).
- Whether any VidInfra variants exceed 720p.
- Vimeo/YouTube provider behavior for the minority tutorials in sampled courses.
