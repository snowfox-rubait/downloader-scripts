# EdgeCourseBD Phase 7.1 Diagnostic Report

Date: 2026-12-04
Scope: offline diagnostic only. No additional KMS requests were made. No retry or alternative-header experiment was performed. Phase 7 is closed as executed but unsuccessful. Phase 8 remains unauthorized.

## Findings and evidence

### Signer canonical construction

Player JS evidence from archived stage summaries shows `generateAuthHeaders` constructs:

- URL via `new URL(j)`
- method via `(d || "GET").toUpperCase()`
- timestamp via `Math.floor(Date.now()/1e3)`
- nonce via `QI(y?.nonceLength ?? 24)`
- query via `k.search.length > 1 ? k.search.slice(1) : ""`
- signed message via `[method, k.pathname, query, timestamp.toString(10), nonce].join("|")`
- signature via WebCrypto HMAC-SHA256 hex.

Phase 7 signer (`phase7/signer.py`) matches this construction for the executed request shape: `GET`, pathname `/v1/keys`, raw query from the validated KMS URI, Unix-second timestamp, 24-character nonce, HMAC-SHA256 hex. Secret derivation also matches the observed player behavior: trim `cfg.key`, reverse the string, UTF-8 encode for HMAC.

No confirmed canonical-string discrepancy was found.

### Nonce generation

Player `QI` generates a nonce by sampling from charset `Tm` using `crypto.getRandomValues` when available. The archived summaries redact the exact `Tm` charset value, so the exact charset is not verified from archived evidence. Phase 7 used `secrets.token_hex(12)`, producing 24 lowercase hex characters. Length matches; charset equivalence is unverified. Because the nonce is included in the signed message, a charset difference should not matter unless KMS independently validates nonce format. That server-side validation is unverified.

### Query encoding/order

The executed KMS URI was extracted from the media playlist `EXT-X-KEY` URI and validated to contain exactly one `content_id` parameter. The signer used the raw query string. The player uses URL `search.slice(1)`, which preserves the serialized query. No query-order or encoding discrepancy is confirmed for a single-parameter KMS URI.

### Timestamp

Player timestamp is `Math.floor(Date.now()/1e3)`. Phase 7 used `int(time.time())`, equivalent for positive Unix time. Server acceptance window remains unverified. Archived evidence contains no response timestamp or skew measurement from the 403 response.

### Transport inspection

Phase 7 transport (`phase7/transport.py`) uses `urllib` with a no-redirect handler, no cookie jar, no retry loop, and a one-shot KMS counter enforced before network access on any second attempt. It does not intentionally mutate the URL or auth headers. Differences from a browser player request remain: browser/Shaka requests carry browser-generated headers such as User-Agent, Origin/Referer, Accept, and fetch metadata; `urllib` sends a Python user agent and does not add Origin/Referer. This is a verified transport difference, but it is not a confirmed cause of the 403.

### Player configuration and request construction

Execution evidence shows proof verification passed, player config parsing passed, and KMS URI validation passed before the single request. No player-contract drift was detected by the Phase 7 checks: `cfg.key` was present under the `cfg` contract, HLS URL shape validated, media playlist contained an `EXT-X-KEY` URI, and the KMS URI matched the expected host/path/query shape.

### Archived 403 metadata

Archived sanitized evidence contains only request count `1`, HTTP status `403`, failure category `http_error`, and validation booleans. Response headers and body were not archived. The 403 therefore cannot be attributed to a specific server check from archived metadata.

## Confirmed versus unverified causes

Confirmed:
- Exactly one KMS request was made.
- The request returned HTTP 403.
- Proof, player-config, and KMS-URI validation passed before the request.
- Signer canonical construction matches archived player JS for method/path/query/timestamp/nonce/HMAC shape.
- Transport enforced one-shot behavior, no redirects, no cookie jar, and no retry loop.
- Browser-vs-urllib header context differs.

Unverified hypotheses:
- KMS rejects non-browser header context such as User-Agent, Origin, Referer, or fetch metadata.
- KMS validates nonce charset beyond length/signature coverage.
- KMS timestamp window or replay policy rejected the request.
- KMS binds authorization to additional properties such as IP, session, player instance, or content state.
- `cfg.key` rotated or the derived secret scope differs from the sampled player flow.
- The selected media-playlist key URI is not the exact URI the browser player would request for the same playback state.

No cause is claimed without evidence.

## Relevant code locations

- `phase7/signer.py`: KMS URL validation, secret derivation, canonical message, HMAC headers.
- `phase7/transport.py`: no-redirect opener, one-shot KMS transport, response length validation.
- `phase7/execute.py`: proof gate, player-config fetch, metadata playlist extraction, single KMS call.
- `offline_impl/edgecourse_offline/vidinfra.py`: closed Phase 4 player-config parser contract.
- Archived player evidence: LXC 261 stage17/stage18 summaries under `/root/edgecourse-research/out17/` and `/root/edgecourse-research/out18/`.

## Tests added and results

Added regression test `test_canonical_message_matches_player_construction` in `phase7/test_phase7_offline.py`, locking the signer to the player canonical form for trimmed/reversed secret, method, pathname, query, timestamp, and nonce.

Result: Phase 7 offline tests pass (`3 tests`, OK). No live request was made for this diagnostic.

## New live test justification

A narrowly scoped new live test is not justified yet. The diagnostic found no confirmed signer discrepancy that a repeat request would validate. A repeat would mainly probe unverified server-side header/nonce/timestamp hypotheses, which the current authorization does not permit. The next justified step is offline evidence collection that does not contact KMS: recover the exact nonce charset and browser request-header contract from archived player assets or a separately approved browser-network observation plan. Only after a concrete discrepancy is identified should a new single-request live test be proposed.
