# EdgeCourseBD Implementation Plan

Date: 2026-12-04
Status: architecture approved with refinements on 2026-12-04. Phases 1-6 offline/mock-only implementation started in `offline_impl/`; phases 7-8 require separate approval. Do not implement live signing or perform live KMS requests until explicitly authorized. See `PHASES.md` for dependencies and acceptance criteria.

## Verdict

Proceed to implementation planning with an in-process yt-dlp integration, not a separate custom HLS downloader. The RSC resolver remains provider-independent. VidInfra key retrieval is gated by an enrollment proof that binds the authenticated EdgeCourseBD account to the specific enrollment/course/lesson. Stock yt-dlp plugin points are sufficient for extraction, but downloader customization must be in-process because yt-dlp registers plugin specs for extractors/postprocessors, not downloaders.

## Evidence updates

### Enrollment proof observations

Authenticated browser inspection on 2026-12-04 loaded `/mycourses` with 3 enrolled courses. Card title and Continue links used enrollment-scoped URLs:

- HSC Academic Statistics Course -> `/mycourses/152`
- HSTU + GST Crash Course 2.0 -> `/mycourses/226`
- HulkStrike Varsity A Unit Admission-25 -> `/mycourses/364`

The HSC lesson deep link `/mycourses/152?lesson=40659` loaded authenticated, showed the expected lesson title/duration, and rendered a VidInfra player. Earlier research mapped public course IDs 536 -> enrollment 226 and 362 -> enrollment 364; HSC public course 152 and enrollment 152 are numerically equal in the sampled account. Cards do not expose a distinct public `/courses/{id}` link, so proof must key off authenticated `/mycourses/{enrollmentId}` targets and derive public-course mapping by outline/title/tutorial matching rather than trusting a user-supplied enrollment ID.

### cfg.key scope/lifetime

Stage 19 compared VidInfra player configs for 8 sampled tutorials across public courses 152, 536, 570, and 362, including demo and non-demo videos. Results:

- `cfg.key` present in all sampled player configs; length bucket 64-255.
- `cfg.key` identical on immediate refetch for every sampled tutorial.
- `cfg.key` equality was true across all sampled tutorials/courses/demo states.

Known: in the sampled window, `cfg.key` is not per-video and not per-player-session. It is consistent with a per-library/player playback secret for EdgeCourseBD's VidInfra library.

Unverified: rotation period, scope across other VidInfra libraries/accounts, whether KMS binds the secret to `content_id`/library/player version, and whether the value changes after player/config updates. Design must therefore fetch player config per job/lesson, keep the secret memory-only, and handle rotation by one refetch/retry on KMS 403.

### yt-dlp HLS hooks

Installed yt-dlp source inspection found:

- `HlsFD` is the native HLS downloader (`hlsnative`) and supports AES-128 through `Cryptodome` when available.
- `HlsFD` accepts `hls_media_playlist_data`, `extra_param_to_key_url`, and `hls_aes` (`uri`, `key`, `iv`) in the info dict. `hls_aes.key` is validated to 16/24/32 bytes.
- `FragmentFD.decrypter(info_dict)` caches keys by URL and fetches missing keys with `self.ydl.urlopen(self._prepare_url(info_dict, url))`.
- `FragmentFD._prepare_url(info_dict, url)` applies static `info_dict['http_headers']` to manifest, fragment, and key requests. Static headers cannot express per-request KMS signatures.
- yt-dlp plugin specs are registered for extractors (`IE`) and postprocessors (`PP`). No downloader plugin spec was found; downloader selection is fixed through `get_suitable_downloader`.

Preferred integration: in-process `VidInfraHlsFD(HlsFD)` selected by a custom YoutubeDL/downloader factory in the EdgeCourseBD integration. It overrides the key-fetch/decrypter boundary so KMS-host key requests are signed per request by a key-provider callback held outside the info dict. Reject primary use of `hls_aes.key` in the info dict because info dicts can be dumped/logged; reserve it only as a compatibility fallback with dump redaction and explicit review.

## Proposed modules

### `edgecourse_resolver`

Provider-independent RSC resolution.

- Decode Next flight payloads from public course HTML.
- Locate the course object and walk `section_headers -> modules -> tutorials` in order.
- Emit `CourseRecord` and `TutorialRecord` values.
- Classify provider kind from tutorial fields: `vidinfra`, `youtube`, `vimeo`, or `none`.
- No enrollment logic, no player-config fetching, no HLS key handling, no signing.

Interface:

```python
resolve_course(public_course_id: int) -> CourseRecord
resolve_tutorial(public_course_id: int, tutorial_id: int) -> TutorialRecord
```

`TutorialRecord` fields: `course_public_id`, `tutorial_id`, `order_index`, `path_ids`, `indicator`, `is_demo`, `provider_kind`, `provider_locator`, `link_fields`.

### `enrollment_proof`

Binds the authenticated EdgeCourseBD account to a specific course/lesson.

Interface:

```python
class EnrollmentProofProvider:
    def prove(public_course_id: int, tutorial_id: int) -> EnrollmentProof: ...

class EnrollmentProofVerifier:
    def verify(proof: EnrollmentProof, tutorial: TutorialRecord) -> None: ...
```

`EnrollmentProof` fields: `enrollment_id`, `public_course_id`, `tutorial_id`, `course_title`, `lesson_title`, `provider_host`, `proof_method`, `issued_at`, `expires_at`, `evidence`.

Contract requirements:

- The issuer must start from an authenticated EdgeCourseBD session, not from a user-supplied enrollment ID.
- The issuer loads `/mycourses`, extracts enrollment IDs from authenticated Continue/title hrefs, and rejects any enrollment ID not present in that account's list.
- The issuer maps enrollment ID to public course ID by authenticated course title plus outline/tutorial fingerprint matching against the RSC resolver output. Known sampled mappings may be used as test fixtures, not as the sole production rule.
- The issuer opens `/mycourses/{enrollmentId}?lesson={tutorialId}` in the same authenticated session and requires the lesson to load with matching title and provider host.
- The proof is scoped to one public course and one tutorial, short-lived, and bound to the issuing session/account context. Account mismatch fails verification.
- Proof storage, if any, contains only IDs/titles/timestamps/evidence flags. No cookies, tokens, passwords, or provider secrets are stored.

Initial provider: browser-mediated proof using the Secure Vault login flow. Future provider: API-mediated proof only after the EdgeCourseBD my-courses API shape and token handling are verified without credential export.

### `provider_router`

- Accepts `TutorialRecord` plus optional `EnrollmentProof`.
- For `is_demo=false`, requires a valid proof before any provider key retrieval.
- Dispatches YouTube/Vimeo to yt-dlp delegation and VidInfra to `vidinfra_provider`.
- Non-video indicators are returned as structured non-downloadable items unless a separate material/exam design is approved.

### `vidinfra_provider`

Provider-specific VidInfra integration. No signing implementation is authorized by this plan.

Interfaces:

```python
class PlayerConfigProvider:
    def get_config(tutorial: TutorialRecord, proof: EnrollmentProof) -> PlayerConfig: ...

class KmsSigner:
    def sign(method: str, url: str) -> dict[str, str]: ...

class KeyProvider:
    def get_key(key_url: str, proof: EnrollmentProof) -> KeyMaterial: ...
```

- `PlayerConfig` holds the player secret in a redacted secret wrapper with memory-only lifetime.
- `KeyMaterial` is a context-managed byte holder; repr/log output shows length only.
- Playlist parsing returns master/media playlist shapes and key URI shapes without logging full query values.
- KMS requests are signed per request for the KMS host only, after implementation approval.
- Key responses are validated for AES-128 length before use.

### `ytdlp_integration`

- `EdgeCourseIE`: yt-dlp extractor plugin that uses `edgecourse_resolver` and `provider_router` to emit formats.
- `VidInfraHlsFD`: in-process `HlsFD` subclass selected by the integration's YoutubeDL factory for VidInfra HLS formats.
- `VidInfraKeyProvider` callback is stored in downloader params/runtime objects, not in the info dict.
- The downloader overrides the key-fetch boundary used by `FragmentFD.decrypter` so KMS key GETs are signed and validated; segment/manifest requests keep normal yt-dlp header handling.
- Compatibility shims check yt-dlp version and required method signatures at startup; mismatch fails closed.

### `download_orchestrator`

- Owns job state, output paths, concurrency limits, cancellation, and cleanup.
- Downloads into per-lesson temp directories and atomically renames only on success.
- On failure/cancel, removes partial fragments, `.ytdl` state, and temp outputs for that lesson.
- Playlist jobs isolate per-lesson failures according to explicit skip/fail policy.

### `redaction`

- Structured logging with field allowlists.
- Secret wrappers redact repr/str/json.
- Log scanner rejects player secrets, derived secrets, signatures, nonces, key bytes, full KMS query values, cookies, and tokens.

## Dependencies

- yt-dlp pinned to a tested version range; compatibility tests must cover the HlsFD/FragmentFD boundary.
- pycryptodomex for yt-dlp native AES-128 HLS decryption.
- ffmpeg for merge/fixup paths where yt-dlp requires it; native HLS remains preferred for VidInfra key handling.
- Browser/Secure Vault flow for initial enrollment proof; no raw credential export.
- pytest for mocked unit tests and separately marked authorized integration tests.

## Test coverage

### Mocked unit tests

- RSC resolver fixtures for courses 152/536/362/570: order, duplicates, indicator filtering, provider classification.
- Enrollment proof verifier: valid proof, expired proof, wrong tutorial, wrong public course, enrollment ID not in account list, account mismatch.
- Provider router: non-demo without proof refuses key retrieval; demo path does not require proof; YouTube/Vimeo routing does not touch VidInfra code.
- Secret handling: secret wrapper redaction, log scanner, no secret in exception messages.
- Key-provider fakes: 403 refetch-once behavior, malformed key length, timeout/5xx bounded retry, player-contract drift.
- Concurrency: multiple KMS key requests use unique nonce/timestamp per request in the fake signer; key cache is single-flight per key URL; concurrent lessons do not share mutable secret state incorrectly.
- Credential rotation: fake config provider returns secret A, KMS fake returns 403, refetch returns secret B, retry succeeds once; second 403 fails closed.
- Partial-download cleanup: simulated fragment failure/cancel removes temp fragments and does not create final output.
- yt-dlp compatibility: contract tests assert `HlsFD`, `FragmentFD.decrypter`, `_prepare_url`, `hls_aes`, and downloader selection behavior for pinned yt-dlp versions.

### Authorized integration tests

Marked separately and skipped unless an authorized enrollment proof is available.

- Lesson 40659 enrollment proof: authenticated my-courses contains enrollment 152; deep link loads lesson 40659 with matching title/provider.
- Resolver integration: public course 152 tutorial 40659 maps to the same lesson/provider as the authenticated deep link.
- Player-config integration: config key present; logs show presence/length bucket only.
- Playlist integration: master/media playlists resolve; media playlist contains AES-128 KMS key URI shape.
- Key retrieval integration, after signing implementation approval: signed KMS request returns HTTP 200 and 16-byte key length only; key material is discarded and never logged.
- Format-resolution integration: yt-dlp integration returns 720p/480p formats without media download.
- Negative integration: unsigned KMS request remains 403; proof for a different lesson does not authorize lesson 40659.

## Security requirements preserved

- EnrollmentProofs are issuer-authenticated with an internal MAC, nonce, session binding, and expiry; matching ID fields alone are not trusted.
- Memory-only playback secrets; no intentional disk persistence, logging, or serialization. Python zeroization is best-effort only and must not be claimed as reliable.
- HLS key caching is job-scoped, thread-safe, single-flight, and invalidatable; plaintext key material is never shared across unrelated jobs.
- Initial yt-dlp version is pinned to `2026.11.23`; compatibility failure stops the VidInfra path with no silent stock-HLS fallback.
- Cookie Master/session acquisition supplies authenticated session evidence only and is not coupled to VidInfra signing/KMS logic.
- Log redaction for secrets, signatures, nonces, key bytes, cookies, tokens, and full KMS query values.
- Bounded retries: one config refetch/retry on KMS 403; bounded timeout/5xx retries for key GET only.
- Key-length validation before decryption.
- Fail-closed behavior on missing proof, account mismatch, player-contract drift, malformed auth config, invalid key response, or yt-dlp compatibility mismatch.
- RSC resolver remains independent of provider authentication logic.

## Unresolved risks

- EdgeCourseBD enrollment API shape is unverified; browser-mediated proof is the initial contract but is more fragile than an API proof.
- Enrollment-to-public-course mapping must be derived robustly; sampled mappings are fixtures, not a universal rule.
- `cfg.key` appears library-scoped in samples, increasing blast radius if mishandled; rotation period and cross-library scope remain unverified.
- KMS timestamp acceptance window, replay policy, and extra server checks remain unverified.
- yt-dlp has no downloader plugin spec; `VidInfraHlsFD` subclassing is in-process and version-sensitive.
- Passing AES keys through yt-dlp info dicts would create dump/log leakage risk; the design avoids that as the primary path.
- Concurrent fragment downloads require thread-safe key caching and secret handling.
- Player implementation drift can break config parsing or signing scope; contract tests must fail closed.
- Captions, live classes, exams, materials, and >720p variants remain outside the first implementation slice.
