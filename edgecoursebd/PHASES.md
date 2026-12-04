# EdgeCourseBD Phase Breakdown

Date: 2026-12-04
Status: phases 1-6 approved for offline/mock-only implementation. Phases 7-8 require separate approval. No live KMS requests or live signing are authorized.

## Refinements applied

- EnrollmentProof provenance: proofs are issued only by an authenticated issuer and carry an internal MAC, issuer ID, nonce, session binding, and expiry. Constructing matching ID fields without a valid issuer MAC must fail verification.
- Python secret handling: guarantee no intentional persistence, logging, or serialization of playback secrets. Do not claim reliable memory zeroization; Python strings, interpreter copies, and garbage collection make zeroization best-effort only.
- HLS key caching: job-scoped, thread-safe, single-flight, and invalidatable. Plaintext key material is never shared across unrelated jobs.
- yt-dlp pin: initial pinned version is `2026.11.23`. Compatibility failure stops the VidInfra path; no silent fallback to stock HLS downloading.
- Cookie Master boundary: Cookie Master/session acquisition only supplies authenticated session evidence. It is not coupled to VidInfra signing or KMS logic.
- Phase 2 trust boundary: enrollment and lesson-load evidence is obtained by the issuer from a trusted session-provider interface. Callers cannot inject fabricated evidence into the issuer. The issuer MAC key has no ordinary application accessor; Python in-process introspection by hostile code is out of scope.
- Phase 5 separation: mocked key-provider/decryptor tests are separate from yt-dlp compatibility tests. Mocked success is not verified real VidInfra compatibility. The pinned HlsFD integration must receive key material through runtime objects, not serializable info dictionaries.
- Phase 6 leakage scope: debug logging, tracebacks, nested object repr, job-state serialization, temporary filenames, cancellation errors, and retry errors are covered.
- Phase gates: completion of Phase 6 does not authorize Phase 7. Live KMS signing/retrieval and actual media downloads each require separate explicit approval.

## Phase 1: RSC resolver

Dependencies: none.

Acceptance criteria:
- Decodes Next flight payloads and locates the course object.
- Walks sections/modules/tutorials in order with path IDs.
- Classifies provider kind as VidInfra, YouTube, Vimeo, or none.
- Contains no enrollment, player-config, HLS key, or signing logic.
- Unit tests cover ordering, duplicates, indicator filtering, and provider classification with synthetic fixtures.

## Phase 2: Enrollment verification

Dependencies: phase 1 tutorial records.

Acceptance criteria:
- Issuer accepts only authenticated session evidence containing the enrollment ID.
- Issuer requires same-session lesson-load evidence and provider/title match.
- Proof is opaque/internally authenticated, short-lived, session-bound, and scoped to one course/lesson.
- Verifier rejects forged proofs, expired proofs, wrong tutorial/course, and account/session mismatch.
- Cookie Master/session acquisition is an interface boundary only; no VidInfra/KMS coupling.

## Phase 3: Provider routing

Dependencies: phases 1-2.

Acceptance criteria:
- Non-demo tutorials require valid enrollment proof before provider key paths.
- Demo tutorials do not require enrollment proof.
- YouTube/Vimeo route to delegation decisions without VidInfra code.
- VidInfra route stops on yt-dlp compatibility failure.

## Phase 4: Player and playlist parsing

Dependencies: phase 3 routing decisions.

Acceptance criteria:
- Player config parser detects key presence and returns secrets only through redacted secret wrappers.
- Master/media playlist parsers extract variants, key URI shape, segment count, and AES-128 method.
- Parser failures fail closed with redacted errors.
- No live KMS request and no live signing implementation.

## Phase 5: Mocked HLS integration

Dependencies: phase 4 parsers; yt-dlp compatibility contract.

Acceptance criteria:
- Job-scoped key cache is thread-safe, single-flight, and invalidatable.
- Mock key provider supplies test key material; key length is validated.
- Mock HLS flow decrypts only through injected fake decryptor in tests.
- Cross-job isolation and stale-key invalidation tests pass.
- Compatibility failure stops VidInfra path rather than falling back to stock HLS.

## Phase 6: Security tests

Dependencies: phases 1-5.

Acceptance criteria:
- Secret wrappers redact repr/str/json/pickle paths and reject serialization.
- Exceptions and crash-report formatting do not leak secrets, signatures, nonces, key bytes, cookies, tokens, or full KMS query values.
- Log scanner tests pass on representative success/failure logs.
- Documentation states Python zeroization limitations accurately.

## Implementation status (2026-12-04)

- Phase 1: implemented offline; acceptance test passed.
- Phase 2: implemented offline with trusted session-provider issuance; acceptance tests passed. Limitation: Python cannot protect the MAC key from hostile in-process introspection; protection is against ordinary application access.
- Phase 3: implemented offline; acceptance test passed.
- Phase 4: implemented offline; acceptance test passed. Live signer remains disabled.
- Phase 5: mocked HLS tests passed locally. Separate pinned yt-dlp compatibility test passed in LXC 261 with yt-dlp `2026.11.23`, verifying HlsFD key receipt without info-dict secrets. This does not verify real VidInfra KMS compatibility.
- Phase 6: leakage tests passed for debug logging, tracebacks, nested repr, job-state serialization, temporary filenames, cancellation, and retry errors.
- Phase gate: Phase 6 completion does not authorize Phase 7.
- Closure status: Phases 1-6 are closed on 2026-12-04 after final source-code review. Implementation archived in `snowfox-rubait/downloader-scripts` commit `bdad49871e34b676b4b816d1b00eb7b7cef930ef`. Complete local pytest, LXC 261 compatibility/key-guard, review, pinned, and closure outputs are archived under `test-evidence/`. Phase 7 remains unstarted and unauthorized; Phase 8 remains separately gated.

## Phase 7: Authorized KMS integration test

Dependencies: phases 1-6 complete; separate explicit approval.

Acceptance criteria:
- Uses enrolled lesson 40659 with valid enrollment proof.
- Verifies signed KMS key retrieval status and AES-128 key length only.
- Does not log or persist key material, signatures, nonces, player secrets, cookies, or tokens.
- Does not download media.

## Phase 8: Actual media download test

Dependencies: phase 7 success; separate explicit approval.

Acceptance criteria:
- Downloads one authorized enrolled lesson or bounded section.
- Verifies output integrity and partial-download cleanup behavior.
- Confirms no secret leakage in logs/artifacts.
- Stops on authorization, compatibility, or player-contract failure.
