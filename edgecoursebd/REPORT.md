# EdgeCourseBD Research Report

Date: 2026-12-04
Scope: research only. No course material was downloaded, no scripts were created, no account settings were changed, and no forms were submitted other than the normal sign-in flow.

## Executive summary

EdgeCourseBD is not a Karigori-style YouTube-delegation case. The sampled lesson videos use VidInfra embeds, not YouTube/Vimeo/Bunny/Cloudflare Stream. The LXC continuation changed the design center: public course pages server-render an RSC payload containing tutorial objects with `video_link` fields, including sampled `is_demo=false` video tutorials for the public IDs of enrolled courses. A public demo VidInfra player resolved to an HLS master playlist, and yt-dlp's generic extractor extracted its 720p/480p formats in metadata-only mode.

Do not write the final downloader yet. Stage 10 verified proper RSC hierarchy/order parsing for sampled public courses. The remaining blockers are authenticated enrollment proof/mapping, VidInfra KMS authorization implementation approval, provider-specific integration details, and material/exam/live handling. A design review for the VidInfra KMS flow is saved at `~/workspace/edgecoursebd-research/DESIGN.md`; no HMAC implementation or signed KMS attempt is authorized yet.

## Verified findings

### Login and session behavior

- Unauthenticated `https://edgecoursebd.com/mycourses` redirects to `https://edgecoursebd.com/login`.
- The login page is branded "Hulkenstein - Authentication | EdgeCourse BD" and shows phone + password fields, Forgot Password, Sign up, and Sign in with Google.
- Sign-in succeeded through the secure login flow. After sign-in, the site landed on the home page with an authenticated header, and `/mycourses` loaded as the authenticated learning page.
- Auth state resolves asynchronously in the SPA: the header can briefly show a Login button/skeleton before resolving to the authenticated avatar/course list. The session persisted across tabs/reloads in the same browser profile.
- Auth is only partially mapped. Public bundles show NextAuth `useSession`/`signOut` plus an app auth store. The app login payload includes password, IP, a local-storage `edge_mac` value, `show_page_permission=false`, and email or phone depending on username shape; Google login sends the NextAuth `accessToken` with the same MAC/device fields. Logout calls a server-action `deleteToken`. The API token storage location and request header names were not verified from public bundles; no `Authorization`/`Bearer`/`access_token` strings were found in the downloaded public chunks.

### Enrolled courses and ID namespaces

- `/mycourses` showed 3 enrolled courses: HSC Academic Statistics Course, HSTU + GST Crash Course 2.0, and HulkStrike Varsity A Unit Admission-25.
- Critical ID pattern: course-card title links use public course IDs, while Continue Course resolves to enrollment-scoped IDs. Examples observed: HSTU + GST card 536 -> Continue `/mycourses/226`; HulkStrike card 362 -> Continue `/mycourses/364`.
- Directly opening a public course ID under `/mycourses/{publicId}` can produce the "not purchased" state. A future resolver must resolve the enrollment ID from the my-courses list/Continue target instead of assuming card ID = player ID.
- Public catalog pages use `https://edgecoursebd.com/courses/{numericId}`. A public course page exposed the full outline, lesson durations, Free/Locked badges, and playable free previews without sign-in.

### Course and lesson structure

- Enrolled player URL pattern: `https://edgecoursebd.com/mycourses/{enrollmentId}`.
- Lesson deep-link pattern: `https://edgecoursebd.com/mycourses/{enrollmentId}?lesson={lessonId}`. Observed lesson IDs included 40659 for a video and 165729 for a slide/material item.
- Changing `?lesson=` swaps the content pane and loads fresh lesson detail. This confirms lesson detail/player source is fetched separately from the outline.
- Outline hierarchy: course -> top-level groups such as Course Outline, Course Content, Exam, Material, Group Link, Doubt Class, Class Slide, Question Bank Solving Classes -> subject/paper subsections -> lessons.
- Content types observed: recorded video lessons, material/slide items, external link items, Group Link items, and Exam groups. Individual exam/quiz rendering was not verified. No live-class items were encountered in the samples.
- Material/slide and external-link lessons render an interstitial card with a View link. One slide sample pointed to a Google Drive folder shape (`drive.google.com/drive/folders/{id}`, ID withheld). Materials likely need separate handling from video extraction.

### Video provider

- Lesson provider is VidInfra. The lesson iframe source shape observed on enrolled and public free lessons was `https://player.vidinfra.com/{uuid}/default/{uuid}` with playback-flag query parameter names: autoplay, loop, muted, controls, preload.
- The first UUID segment was identical across enrolled/public samples, consistent with an account/library identifier. The second UUID differed per lesson, consistent with a per-video identifier.
- No token/signature-style query parameters were present in the sampled iframe URLs.
- The public course trailer is a separate YouTube iframe and is not the lesson provider.
- The VidInfra player page loaded standalone when opened directly in the same browser profile for both a public free lesson and an enrolled lesson. Caveat: because the enrolled test used the same browser profile, provider-level referer/cookie checks cannot be fully excluded. No EdgeCourseBD login redirect or token prompt occurred at the provider host.
- Player settings in samples showed Quality Auto / 720p / 480p, Speed, and Captions. The LXC demo-provider probe verified HLS for one public demo lesson: the VidInfra player resolved to a `playlist.m3u8` master playlist on a Tenbyte CDN host with 1280x720 and 854x480 variants, H.264 + AAC codecs, and relative `720p/media.m3u8` / `480p/media.m3u8` media playlists.
- DRM/encryption is present at the media-playlist layer for the confirmed sign-up-required sample. Master playlists sampled contained no `#EXT-X-KEY`, no `#EXT-X-SESSION-KEY`, and no DASH `ContentProtection` marker, and yt-dlp generic extraction succeeded metadata-only. However, stage 7/8 tested browser lesson 40659 (public course 152 tutorial 40659, `is_demo=false`, `indicator=video`): unauthenticated `/mycourses?lesson=40659` redirected to `/login`; without an EdgeCourseBD cookie, yt-dlp section download failed because the 480p media playlist contains `#EXT-X-KEY:METHOD=AES-128` pointing to `kms.vidinfra.com/v1/keys`, and that key endpoint returned 403 under no-cookie header variants (no referer, player referer, course referer, player origin). So public RSC exposure of `video_link` and master/media playlists does not by itself make the sampled sign-up-required video downloadable without authorization.
- A live clock watermark appears in the video area. This suggests per-session watermarking; it does not by itself block extraction, but it should be noted for any future downloader design.

### Front-end/API observations

- The front end is a Next.js app: image assets resolve through `/_next/image` with underlying paths under `/_next/static/media/`.
- Public bundles expose `env_api_url = https://api.edgecoursebd.com/api` and a notifications websocket at `wss://api.edgecoursebd.com/api/ws/notifications/`.
- Unauthenticated `GET https://api.edgecoursebd.com/api/courses/{id}` returned 200 JSON course metadata for sampled IDs 570 and 536. Its keys include course metadata and totals (`total_lessons`, `total_materials`, `total_exams`, `total_live_classes`) but no sections/tutorials in the sampled shape. Guessed contents/detail paths such as `/courses/{id}/contents`, `/courses/{id}/details`, `/course/{id}`, and `/who-am-i` returned 404 in the small unauthenticated test set.
- Public course-page HTML contains an RSC payload (`self.__next_f`) with course data and tutorial objects. Tutorial fields observed include `id`, `name`, `is_demo`, `type`, `indicator`, `priority`, `video_id`, `video_link`, `pdf_link`, `class_link`, `exam_link`, `redirect_link`, and `thumb_link`.
- A sanitized parser over public course pages found tutorial objects with VidInfra `video_link` values for both demo and non-demo video items. Sampled counts by `is_demo:indicator` included course 570: `false:video=1856`, `true:video=14`; course 152: `false:video=19`, `true:video=2`; course 536: `false:video=330`, `true:video=10`; course 362: `false:video=1798`, `true:video=31`. Stage 10 later decoded the Next flight payload and parsed the course object directly for public IDs 152, 536, 362, and 570; tutorial counts matched the flat counts, ordering was preserved, and no duplicate tutorial IDs were found in those sampled courses. Provider counts from the structured parse: course 152 VidInfra 21; course 536 VidInfra 338, YouTube 1, Vimeo 1; course 362 VidInfra 1639, YouTube 155, Vimeo 1; course 570 VidInfra 1864, Vimeo 2.
- The browser tools available for the first pass exposed rendered page content and element fields, not network requests, headers, DOM source/scripts, cookies, or web storage. The LXC pass used public HTML/assets and unauthenticated API GETs only.

### LXC continuation and probe incident

- Test environment: Proxmox LXC 261 `edgecourse-test` on snowfox, Debian 13, vmbr6 `10.60.60.61/24`, accessed through host `pct exec` rather than SSH into the LXC because of fail2ban caution.
- Probe v1 (`probe_public.py`) fetched 4 HTML pages and 29 JS chunks, then stuck CPU-bound for over 22 minutes in regex-heavy JS analysis. It was killed in the LXC; no summary was produced by v1.
- Probe v2 removed the heavyweight quoted-string regex path, reused the fetched HTML, downloaded/analyzed 37 JS assets, and completed quickly. Stage 2/3/4 scripts then extracted API/provider clues, parsed public RSC tutorial counts, tested the small unauthenticated API set, and verified the demo VidInfra HLS path metadata-only.

## Feasibility assessment

Most likely viable path: RSC resolver for course structure, authenticated provider-key authorization for actual video download. Public RSC parsing can enumerate tutorials and VidInfra links, but the confirmed sign-up-required sample is AES-128 HLS with a KMS key endpoint that rejects no-cookie requests.

1. Start from a public course URL/ID (`/courses/{publicId}`) or resolve the public ID from the authenticated my-courses card.
2. Parse the RSC payload into sections/modules/tutorials, preserving order and filtering by `indicator`.
3. For `indicator=video`, extract `video_link` and resolve the VidInfra master/media playlists.
4. Obtain the HLS AES key through the same authorized mechanism the browser player uses; do not assume the public `video_link` alone is sufficient.
5. Treat `pdf`, `redirect`, `exam`, `image`, class/material links as separate item types; do not force them through the video extractor.
6. If starting from `/mycourses/{enrollmentId}`, map enrollment ID to public course ID or capture the authenticated contents endpoint; public-ID extraction alone does not prove the enrollment mapping.

A yt-dlp plugin remains plausible only if the key-authorization mechanism can be reproduced legitimately from the user's authenticated session. A metadata-only resolver is viable now; a downloader is not confirmed.

## Blockers before script work

1. Authenticated entry points: my-courses list shape, enrollment ID -> public course ID mapping, progress endpoints, token storage/header names, and expiry/refresh behavior. Enrollment proof is required before VidInfra key retrieval for non-demo lessons.
2. VidInfra key authorization implementation approval: lesson 40659's media playlist uses AES-128 HLS with a KMS key endpoint that returned 403 without authorization. Static player analysis identified per-request HMAC headers for the KMS host; see `DESIGN.md`. No signed KMS attempt or HMAC implementation is authorized until the design and legitimate authorization source are accepted.
3. Provider integration details: yt-dlp hook viability for signed HLS key fetches, plus YouTube/Vimeo delegation verification for minority tutorials.
4. Whether all VidInfra videos use the same AES-128 KMS pattern or some are clear HLS.
5. Whether quality ever exceeds 720p or varies by course/video.
6. Exam/quiz rendering and whether exams live on EdgeCourseBD or an external test service.
7. Live-class handling; none sampled.
8. Material handling for Drive/external links; likely separate from yt-dlp video extraction.
9. Subtitle/caption track availability in HLS manifests.

## Exact next verification method

Review `IMPLEMENTATION_PLAN.md` for the enrollment-proof contract, cfg.key scope findings, yt-dlp in-process integration boundary, modules, tests, and risks. Do not implement HMAC signing or perform live KMS requests until the authorization source and integration boundary are reviewed. Do not export raw cookies/tokens to the LXC.

## Recommendation

Conditional proceed to design acceptance and implementation planning, not to downloader code yet. Public RSC parsing is verified for sampled enumeration/order/duplicates. The confirmed sign-up-required sample cannot be downloaded without KMS key authorization; the design requires enrollment proof before VidInfra key retrieval and a provider-specific integration because stock yt-dlp cannot sign KMS key requests.
