# EdgeCourseBD Phase 7.2 Offline Evidence Report

Date: 2026-12-04
Scope: offline evidence recovery only. No KMS requests, live traffic capture, authentication changes, retries, media downloads, or Phase 8 work were performed.

## Findings

### Nonce charset `Tm`

Exact `Tm` charset could not be recovered from archived evidence.

Evidence:
- Archived player summaries show `QI` samples nonce characters from `Tm` using `crypto.getRandomValues` when available: LXC 261 `/root/edgecourse-research/out18/stage18_summary.json`, `function QI` snippet.
- The same archived snippets show `Tm` redacted. The redaction is explained by the stage sanitizer at `stage4_vidinfra.py:43`, which replaces `[A-Za-z0-9_-]{40,}` with `{redacted}` before summaries are written.
- Archived LXC evidence contains sanitized summaries and player HTML, not the raw TenbytePlayer JS asset needed to recover the exact charset.

Conclusion: nonce length `24` is verified; exact charset is not recoverable offline from existing evidence. Phase 7 used 24 lowercase hex characters (`phase7/signer.py`). No server-side nonce-charset requirement is verified.

### Browser request-header construction

Archived player evidence shows the TenbytePlayer request filter merges generated auth headers into the existing Shaka request headers when the first request URI hostname equals the KMS hostname: LXC 261 `/root/edgecourse-research/out18/stage18_summary.json`, `registerRequestFilter` snippet (`F.headers={...Q,...Y}`).

Archived Shaka evidence also shows `common-access-token` propagation support in Shaka networking code: LXC 261 `/root/edgecourse-research/out16/stage16_summary.json`, `headers["common-access-token"]` snippet. Prior stage evidence found no `common-access-token` issued in the tested player/master/media flow, so no verified requirement to send it exists.

Browser transport headers such as User-Agent, Origin, Referer, Accept, and fetch metadata are added by the browser networking stack, not constructed in the archived player snippets. Their presence in a browser request is client behavior; archived evidence does not verify that KMS requires them.

### Comparison with Phase 7 request metadata

Phase 7 request construction is recorded in code, not in a captured header dump:
- `phase7/signer.py` generated only `X-Auth-Signature`, `X-Auth-Timestamp`, and `X-Auth-Nonce`.
- `phase7/transport.py` sent those headers through `urllib` with no cookie jar, no redirect following, no retry loop, and a one-shot KMS counter.
- Archived execution metadata (`test-evidence/phase7_result_2026-12-04.json`) records request count, status, and validation booleans only; it does not contain a full header list.

Verified structural difference: browser player requests would include Shaka request headers plus browser transport headers; Phase 7 included auth headers plus `urllib` defaults. This difference is not evidence of a server requirement.

### EXT-X-KEY URI consistency

The player filter signs the Shaka request URI when its hostname is the KMS host. In HLS playback, that URI originates from the media playlist `EXT-X-KEY` URI resolved by Shaka. Phase 7 extracted the `EXT-X-KEY` URI from the selected 480p media playlist and validated host/path/query shape before signing (`phase7/execute.py`, `phase7/signer.py`). This is consistent with the observed player request construction at the URI-shape level.

Not verified: whether the browser player would select the same variant or identical key URI at the same playback state, or whether KMS binds the key URI to additional playback state.

## Limitation

Existing archived evidence is insufficient to recover the exact `Tm` charset or a complete browser header set. Recovering either would require new asset/traffic capture, which is outside this authorization.

## Conclusion

No new verified server requirement was found. The HTTP 403 cause remains unknown. Any future live test requires a separate proposal and explicit approval.
