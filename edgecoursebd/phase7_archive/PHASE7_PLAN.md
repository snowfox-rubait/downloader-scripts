# EdgeCourseBD Phase 7 Execution Proposal

Date: 2026-12-04
Status: planning and offline review only. This document does not authorize implementing the live signer, generating live signatures, contacting `kms.vidinfra.com`, retrieving keys, downloading media, or modifying the closed Phase 1-6 implementation.

## Verdict

Conditional proceed to Phase 7 execution only after explicit approval of the exact scope below. The authentication design is sufficiently specified for a single authorized KMS validation request, but one scope point must be approved explicitly: the exact KMS key URI source. Prior evidence verifies the KMS URI shape from the media playlist, but the current Phase 7 safety boundary prohibits media manifests. If that prohibition is literal, the exact `content_id` query value cannot be constructed from archived sanitized evidence alone. Phase 7 must therefore either use an approved key-URI source that does not fetch manifests during execution, or separately approve metadata-only playlist retrieval solely to extract the `EXT-X-KEY` URI. No segments or media downloads are in scope either way.

## Objective

Validate the VidInfra KMS authentication flow for enrolled lesson `40659` using a valid, session-bound enrollment proof. Success is limited to proving that one signed KMS request is accepted and returns an AES-128-length key response. Key bytes are discarded immediately after length validation.

## 1. Authentication flow

### Verified behavior

- EdgeCourseBD authenticated `/mycourses` shows enrollment-scoped course links. For the sampled account: HSC Academic Statistics Course -> `/mycourses/152`, HSTU + GST Crash Course 2.0 -> `/mycourses/226`, HulkStrike Varsity A Unit Admission-25 -> `/mycourses/364`.
- `/mycourses/152?lesson=40659` loaded in the authenticated session, showed the expected lesson title/duration, and rendered a VidInfra player.
- Public RSC resolution identifies lesson `40659` as public course `152`, `is_demo=false`, `indicator=video`, provider VidInfra.
- VidInfra player config contains `cfg.key`; `player.js` passes it as `auth: { enabled: true, terces: cfg.key }`.
- TenbytePlayer derives the HMAC secret by trimming `cfg.key` and reversing the string.
- The player request filter signs only requests whose hostname is exactly `kms.vidinfra.com`.
- HMAC algorithm is HMAC-SHA256 with hex signature output.
- Signed message is `METHOD|pathname|query|timestamp|nonce`.
- KMS headers are `X-Auth-Signature`, `X-Auth-Timestamp`, and `X-Auth-Nonce`.
- No server-issued challenge was observed. The nonce is client-generated.
- No `common-access-token` issuance or Set-Cookie was observed from player/master/media responses in the tested flow.
- Unsigned/no-cookie KMS key requests for lesson `40659` returned HTTP 403 in prior tests.
- `cfg.key` was identical across 8 sampled demo/non-demo player configs and stable on immediate refetch, consistent with a per-library/player secret in the sampled window.

### Proposed Phase 7 flow

1. Resolve lesson `40659` through the closed Phase 1 resolver contract and confirm public course `152`, `is_demo=false`, `indicator=video`, provider VidInfra.
2. Obtain enrollment evidence only through the trusted session-provider boundary. The issuer internally calls the provider; callers do not inject evidence.
3. Issue an enrollment proof for enrollment `152` and tutorial `40659`. Verify MAC, expiry, session binding, public course ID, and tutorial ID before any VidInfra step.
4. Route through the closed Phase 3 gate. Non-demo VidInfra handling must fail if proof verification fails.
5. Fetch the VidInfra player configuration for lesson `40659` through the approved playback path. Parse only `cfg.key` presence/shape and HLS URL shape. Store `cfg.key` only in `SecretText` memory.
6. Establish the exact KMS key URI from the approved key-URI source. Validate scheme `https`, host exactly `kms.vidinfra.com`, pathname exactly `/v1/keys`, and presence of a single `content_id` query parameter. Do not log the query value.
7. Derive the HMAC secret in memory by trimming `cfg.key` and reversing it. Do not persist or log `cfg.key`, the derived secret, signature, nonce, or full query string.
8. Generate one timestamp and one nonce, construct the signed message, compute HMAC-SHA256 hex signature, and send exactly one `GET` request to the validated KMS URI with the three `X-Auth-*` headers.
9. Record only HTTP status, validation result, and key-length result. If HTTP 200, read the response body into memory only long enough to check length == 16 bytes, then discard it. Do not persist the body.
10. Stop. No manifest segment fetch, no media download, no second KMS request, no Phase 8 work.

### Required components and headers

Components:
- Closed Phase 1 resolver record for lesson `40659`.
- Trusted session provider and Phase 2 issuer/verifier.
- Phase 3 provider router gate.
- Phase 4 player-config parser contract (`cfg.key` only from `cfg` parent).
- Phase 5 compatibility gate for pinned yt-dlp `2026.11.23` if the execution path touches yt-dlp integration code; Phase 7 KMS validation itself should not invoke stock HLS downloading.
- Phase 6 redaction/logging/job-state protections.
- New Phase 7 signer implementation, only after approval, behind the existing `KmsSigner` interface.

Headers for the single KMS request:
- `X-Auth-Signature`: lowercase/hex HMAC-SHA256 output as produced by the approved signer implementation.
- `X-Auth-Timestamp`: Unix seconds decimal string used in the signed message.
- `X-Auth-Nonce`: client-generated nonce used in the signed message.

No `Authorization`, cookie, `common-access-token`, raw `cfg.key`, or derived-secret header is approved.

### Assumptions and unknowns in the flow

- Exact KMS URI source under the no-manifest constraint is unresolved.
- KMS timestamp acceptance window is unverified.
- KMS replay-cache behavior is unverified.
- Whether KMS checks Referer/Origin/IP/user-agent or other properties in addition to HMAC headers is unverified.
- `cfg.key` rotation period and cross-library scope are unverified.
- Whether all VidInfra videos use the same AES-128 KMS flow is unverified; Phase 7 covers lesson `40659` only.
- EdgeCourseBD enrollment API shape remains unverified; Phase 7 uses the trusted session-provider contract, not a newly inferred API.

## Request/response sequence diagram

```mermaid
sequenceDiagram
    participant U as Operator
    participant R as Resolver
    participant S as Trusted Session Provider
    participant I as Proof Issuer/Verifier
    participant P as VidInfra Player Config
    participant K as KMS kms.vidinfra.com
    U->>R: Resolve public course 152 lesson 40659
    R-->>U: TutorialRecord(is_demo=false, provider=vidinfra)
    U->>I: Request proof for enrollment 152 tutorial 40659
    I->>S: evidence_for(152, 40659)
    S-->>I: SessionEvidence(session_binding, enrollment_ids, lesson_loaded, provider_host)
    I-->>U: EnrollmentProof(MAC, expiry, session-bound)
    U->>I: Verify proof against TutorialRecord
    I-->>U: OK or fail closed
    U->>P: Fetch player config for lesson 40659
    P-->>U: cfg.key present (SecretText only), hls_url shape
    U->>U: Validate KMS URI host/path/query shape
    U->>U: Derive secret in memory, build signed message, HMAC-SHA256
    U->>K: GET /v1/keys?content_id=<redacted> with X-Auth-* headers
    K-->>U: HTTP status + body in memory only
    U->>U: Record status + length==16 result, discard body
    U-->>U: Stop; no retry, no media, no Phase 8
```

## 2. Signer implementation design

Implementation location after approval: replace the disabled `LiveKmsSigner` behavior behind the existing `KmsSigner` protocol, or add a Phase 7 signer class implementing the same protocol. The closed Phase 1-6 implementation must not be modified unless Phase 7 approval explicitly includes the signer change.

Signer contract:
- Input: HTTP method and validated KMS URL.
- Output: exactly `X-Auth-Signature`, `X-Auth-Timestamp`, `X-Auth-Nonce`.
- Refuse any method other than `GET` for Phase 7.
- Refuse any URL whose scheme is not `https`, hostname is not exactly `kms.vidinfra.com`, pathname is not exactly `/v1/keys`, or query does not contain exactly one `content_id` parameter.
- No arbitrary URL signing.

HMAC input construction:
- Secret derivation: `secret = reverse(trim(cfg.key))`, held only in memory.
- `METHOD`: uppercase `GET`.
- `pathname`: URL pathname only, expected `/v1/keys`.
- `query`: raw query string without leading `?`, preserving the exact query bytes used in the request URL. Do not decode/re-encode query values for signing unless the approved implementation proves the player does so; prior static analysis indicates the URL query string is used.
- `timestamp`: current Unix time in seconds as a decimal string, generated immediately before signing.
- `nonce`: client-generated random nonce, 24 characters by default in the player. Phase 7 implementation should use a cryptographically secure random generator and the same length/charset only if confirmed from player code during implementation review; otherwise stop for contract review.
- Signed message: `GET|/v1/keys|<query>|<timestamp>|<nonce>`.
- Signature: HMAC-SHA256(secret, signed_message), hex encoded.

Secret lifetime and memory handling:
- `cfg.key` exists only as `SecretText` for the single Phase 7 attempt.
- Derived secret exists only as bytearray-backed secret material for the signing operation.
- Signature and nonce exist only long enough to send the one request.
- Key response body exists only long enough to validate length, then references are dropped and bytearray-backed copies are cleared best-effort.
- Python zeroization is best-effort only; the guarantee is no intentional persistence, logging, serialization, job-state storage, exception text, or temp-file naming with secret material.
- Logs may contain only status, host/path shape, header names, validation result, and key-length result.

## 3. Authorization and safety

Mandatory gates:
- Valid enrollment proof for lesson `40659` is required before player-config secret use or KMS signing.
- Proof must be unexpired, MAC-valid, session-bound, and bound to public course `152` / tutorial `40659`.
- KMS host must be exactly `kms.vidinfra.com`; endpoint pathname must be exactly `/v1/keys`.
- Redirects are not followed for the KMS request. Any 3xx response is a failure.
- No arbitrary URL signing.
- No media segments or media downloads.
- No media manifests unless separately approved as metadata-only key-URI extraction; the default Phase 7 proposal treats manifest fetching as out of scope and therefore requires an approved alternate key-URI source.
- Exactly one KMS request total. No retry on 403, timeout, 5xx, malformed response, or validation failure during Phase 7.
- Fail closed on unexpected player config shape, missing/renamed `cfg.key`, changed KMS host/path/header names, invalid proof, clock-skew guard failure, non-200 status, redirect, wrong key length, or redaction-check failure.

Clock guard:
- Before signing, compare local system time to a trusted local time source available in the execution environment. If skew is above the approved threshold, stop before the KMS request. Player diagnostics treat >120s as warning and >600s as breaking; Phase 7 should use a conservative preflight threshold and record only pass/fail.

## 4. Test procedure

Preflight, offline:
1. Confirm Phase 1-6 closure commit and archived evidence are the baseline.
2. Confirm no closed implementation files are modified by Phase 7 planning.
3. Run offline unit tests for signer URL validation, signed-message construction with fake secret/time/nonce, redaction, proof failure, redirect refusal, and no-retry behavior. These tests must not contact KMS.
4. Confirm the execution environment clock guard passes.
5. Confirm the approved KMS URI source and exact URI validation rules.

Authorized execution, only after explicit Phase 7 approval:
1. Resolve lesson `40659` and verify the tutorial record.
2. Issue and verify the session-bound enrollment proof.
3. Fetch player config and parse `cfg.key` into `SecretText`.
4. Validate the KMS URI shape without logging the query value.
5. Generate one signature and send exactly one `GET` to `https://kms.vidinfra.com/v1/keys?content_id=<redacted>`.
6. Record only:
   - HTTP status code.
   - Whether response validation passed.
   - Whether returned key length equals 16 bytes.
   - Whether redaction scan passed.
7. Discard response body and all secret material immediately after validation.
8. Stop and report. Do not retry, fetch segments, download media, or start Phase 8.

Success criteria:
- Proof verification passed.
- Player config contract passed.
- KMS URI validation passed.
- Exactly one KMS request was sent.
- HTTP status is 200.
- Key length validation result is true.
- Redaction scan found no secret material in logs/artifacts.

Failure criteria:
- Any gate fails, status is not 200, key length is not 16, redirect occurs, response is malformed, or redaction scan fails. The test stops without retry.

## 5. Failure analysis

- HTTP 403: possible causes include invalid signature, stale timestamp, replay rejection, rotated `cfg.key`, wrong `content_id`, additional KMS checks, or enrollment/session mismatch at the provider layer. Handling: record status only, discard secrets, stop. Do not try alternate headers, cookies, raw key headers, or unsigned fallback.
- Timestamp rejection: possible causes include local clock skew or a narrower server window than expected. Handling: preflight clock guard; if KMS rejects, stop and report timestamp failure as unverified server-window behavior. Do not loop with new timestamps in Phase 7.
- Nonce/replay rejection: possible causes include nonce format mismatch, replay cache, or server nonce policy. Handling: stop; do not generate repeated attempts to probe replay behavior.
- Configuration changes: missing/renamed `cfg.key`, changed auth header names, changed KMS hostname/path, or changed signed-message shape. Handling: fail closed as player-contract drift; return to design review.
- Unexpected response format: non-200, redirect, empty body, wrong length, or non-binary body. Handling: record validation failure only; do not persist body; do not decrypt anything.
- Network timeout/5xx: handling is stop after the single attempt. Phase 7 does not include retry/backoff because the objective is one validation request.
- Proof failure: handling is stop before player secret use. Do not weaken enrollment verification or substitute public RSC exposure for authorization.

## 6. Phase 8 boundary

Phase 8 would require separate explicit approval after Phase 7 success. Additional work would include:
- Integrating the validated signer/key provider into the pinned yt-dlp HlsFD path.
- Authorized media download test for one lesson or bounded section.
- Partial-download cleanup verification.
- Output integrity checks.
- Broader failure handling for segment fetch/decrypt errors.
- Separate review of retry policy for key/segment failures.

Phase 7 does not implement or initiate any media download.

## Security and failure-handling checklist

- [ ] Explicit Phase 7 approval recorded before signer implementation or KMS contact.
- [ ] Closed Phase 1-6 baseline identified; no unapproved modifications.
- [ ] Enrollment proof issued only through trusted session provider.
- [ ] Proof MAC, expiry, session binding, course ID, and tutorial ID verified.
- [ ] Player config parsed only for `cfg.key` under `cfg` parent.
- [ ] `cfg.key` and derived secret held only in secret wrappers/memory.
- [ ] KMS URI validated: https, host `kms.vidinfra.com`, path `/v1/keys`, exactly one `content_id`.
- [ ] Signer refuses non-GET and non-KMS URLs.
- [ ] Signed message uses exact pathname/query/timestamp/nonce for the one request.
- [ ] Redirects disabled for KMS request.
- [ ] Exactly one KMS request; no retry.
- [ ] Response body used only for length validation and discarded.
- [ ] Logs/artifacts scanned for secrets, signatures, nonces, key bytes, cookies, tokens, and full query values.
- [ ] Failure stops without alternate auth guessing or enrollment bypass.
- [ ] Phase 8 not started.

## Explicit unresolved assumptions

1. Exact KMS URI source under the no-manifest boundary.
2. Whether `content_id` can be derived from player config/HLS URL shape without fetching a media playlist.
3. KMS timestamp acceptance window.
4. KMS nonce format/replay policy beyond static player analysis.
5. Whether KMS checks Referer/Origin/IP/user-agent or other properties in addition to HMAC headers.
6. `cfg.key` rotation period and whether the sampled shared value remains current at execution time.
7. Whether the player nonce charset/length must match exactly for server acceptance.
8. Whether the KMS response body is always raw 16-byte key material on success.
9. EdgeCourseBD live session-provider implementation details for proof issuance in the execution environment.
10. Whether Phase 7 execution should run in LXC 261 or another approved environment with the pinned yt-dlp baseline available.

## Approval requested

Approve or reject Phase 7 execution with this exact scope: implement the live signer behind the existing interface, run offline signer tests, then perform exactly one authorized KMS retrieval request for lesson `40659` after proof verification, recording only status/validation/key-length results and discarding key material. Approval must also resolve the KMS URI source question: approved non-manifest source, or separate metadata-only playlist retrieval solely to extract the `EXT-X-KEY` URI. No media download or Phase 8 work is included.
